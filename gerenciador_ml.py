import sys
import importlib.util
from importlib.abc import MetaPathFinder, Loader
import pickle
import boto3
from types import ModuleType
from typing import Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GerenciadorModelosML(MetaPathFinder, Loader):
    """
    Meta importer que trata modelos de ML como módulos Python.

    Permite fazer:
        from modelos import modelo_fraude
        resultado = modelo_fraude.predizer(dados)

    Em vez de gerenciar pickles manualmente.
    """

    def __init__(self, bucket_s3: str, prefixo: str = "modelos/"):
        self.bucket = bucket_s3
        self.prefixo = prefixo
        self.s3_client = boto3.client('s3')
        self.cache_modelos = {}
        self.versoes_ativas = {}

    def find_spec(self, nome_completo: str, caminho, objetivo=None):
        """
        Determina se conseguimos resolver esse import.
        Retorna None se não soubermos resolver, ou ModuleSpec caso contrário.
        """
        if not nome_completo.startswith('modelos.'):
            return None

        partes = nome_completo.split('.')

        if len(partes) == 1:
            return self._criar_spec_package(nome_completo)

        nome_modelo = partes[-1]
        versao = self._obter_versao_ativa(nome_modelo)

        if not self._modelo_existe_s3(nome_modelo, versao):
            logger.warning(f"Modelo {nome_modelo} v{versao} não encontrado no S3")
            return None

        logger.info(f"Modelo {nome_modelo} v{versao} encontrado")

        spec = importlib.util.spec_from_loader(
            nome_completo,
            loader=self,
            origin=f"s3://{self.bucket}/{self.prefixo}{nome_modelo}/v{versao}/"
        )

        return spec

    def create_module(self, spec):
        return None

    def exec_module(self, modulo):
        """
        Carrega o modelo do S3 e popula o módulo com seus atributos.
        """
        nome_completo = modulo.__name__
        partes = nome_completo.split('.')
        nome_modelo = partes[-1]

        versao = self._obter_versao_ativa(nome_modelo)
        chave_cache = (nome_modelo, versao)

        if chave_cache in self.cache_modelos:
            logger.info(f"Modelo {nome_modelo} v{versao} recuperado do cache")
            modelo_objeto = self.cache_modelos[chave_cache]
        else:
            logger.info(f"Baixando modelo {nome_modelo} v{versao} do S3...")
            modelo_objeto = self._baixar_modelo_s3(nome_modelo, versao)
            self.cache_modelos[chave_cache] = modelo_objeto

        modulo.__file__ = f"<s3:{self.bucket}/{self.prefixo}{nome_modelo}/v{versao}/>"
        modulo.__loader__ = self
        modulo.__package__ = "modelos"

        modulo.modelo = modelo_objeto
        modulo.versao = versao
        modulo.nome = nome_modelo

        if hasattr(modelo_objeto, 'predict'):
            modulo.predizer = modelo_objeto.predict

        metadados = self._carregar_metadados(nome_modelo, versao)
        if metadados:
            modulo.metadados = metadados
            modulo.acuracia = metadados.get('acuracia')
            modulo.data_treino = metadados.get('data_treino')

        logger.info(f"Módulo {nome_completo} carregado com sucesso")

    def _obter_versao_ativa(self, nome_modelo: str) -> str:
        if nome_modelo in self.versoes_ativas:
            return self.versoes_ativas[nome_modelo]
        return self._buscar_versao_mais_recente(nome_modelo)

    def _modelo_existe_s3(self, nome_modelo: str, versao: str) -> bool:
        chave = f"{self.prefixo}{nome_modelo}/v{versao}/modelo.pkl"

        try:
            self.s3_client.head_object(Bucket=self.bucket, Key=chave)
            return True
        except self.s3_client.exceptions.ClientError:
            return False

    def _baixar_modelo_s3(self, nome_modelo: str, versao: str):
        chave = f"{self.prefixo}{nome_modelo}/v{versao}/modelo.pkl"

        try:
            resposta = self.s3_client.get_object(Bucket=self.bucket, Key=chave)
            modelo = pickle.loads(resposta['Body'].read())
            return modelo
        except Exception as e:
            logger.error(f"Erro ao baixar modelo {nome_modelo}: {e}")
            raise ImportError(f"Não foi possível carregar modelo {nome_modelo}")

    def _carregar_metadados(self, nome_modelo: str, versao: str) -> Optional[dict]:
        chave = f"{self.prefixo}{nome_modelo}/v{versao}/metadados.json"

        try:
            resposta = self.s3_client.get_object(Bucket=self.bucket, Key=chave)
            import json
            return json.loads(resposta['Body'].read())
        except:
            return None

    def _buscar_versao_mais_recente(self, nome_modelo: str) -> str:
        prefixo_versoes = f"{self.prefixo}{nome_modelo}/"

        try:
            resposta = self.s3_client.list_objects_v2(
                Bucket=self.bucket,
                Prefix=prefixo_versoes,
                Delimiter='/'
            )

            versoes = []
            for prefixo_comum in resposta.get('CommonPrefixes', []):
                versao = prefixo_comum['Prefix'].rstrip('/').split('v')[-1]
                versoes.append(int(versao))

            if not versoes:
                raise ValueError(f"Nenhuma versão encontrada para {nome_modelo}")

            return str(max(versoes))

        except Exception as e:
            logger.error(f"Erro ao buscar versões: {e}")
            return "1"

    def _criar_spec_package(self, nome_completo: str):
        spec = importlib.util.spec_from_loader(
            nome_completo,
            loader=self,
            origin="<synthetic>",
            is_package=True
        )
        return spec


def instalar_gerenciador():
    """
    Instala o gerenciador no sistema de imports do Python.
    Deve ser chamado no início da aplicação.
    """
    gerenciador = GerenciadorModelosML(
        bucket_s3="tabajara-ml-models",
        prefixo="producao/modelos/"
    )

    gerenciador.versoes_ativas = {
        'modelo_fraude': '3',
        'modelo_churn': '5',
    }

    sys.meta_path.insert(0, gerenciador)
    logger.info("Gerenciador de modelos ML instalado")

    return gerenciador


if __name__ == "__main__":
    instalar_gerenciador()

    from modelos import modelo_fraude

    transacao = {
        'valor': 1500.00,
        'horario': '23:45',
        'local': 'exterior'
    }

    print(f"Modelo: {modelo_fraude.nome}")
    print(f"Versão: {modelo_fraude.versao}")
    print(f"Acurácia: {modelo_fraude.acuracia}")

    resultado = modelo_fraude.predizer(transacao)
    print(f"Risco de fraude: {resultado}")