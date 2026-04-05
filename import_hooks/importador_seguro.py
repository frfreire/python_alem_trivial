import sys
import ast
import hmac
import hashlib
import importlib.util
from importlib.abc import MetaPathFinder, Loader
import redis
from typing import Optional, Set, Dict
import logging
from datetime import datetime
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ImportadorSeguro(MetaPathFinder, Loader):
    """
    Meta importer com múltiplas camadas de segurança para carregar
    módulos de fontes não confiáveis.
    """

    MODULOS_PERMITIDOS = {
        "modulo_confiavel",
        "utilitarios_internos",
        "processador_dados",
        "validador_entrada"
    }

    COMANDOS_PROIBIDOS = {
        'exec', 'eval', 'compile', '__import__',
        'open', 'file', 'input', 'raw_input'
    }

    MODULOS_SISTEMA_PROIBIDOS = {
        'os', 'sys', 'subprocess', 'socket',
        'ctypes', 'pickle', 'marshal', 'importlib'
    }

    def __init__(self, prefixo_redis: str = "modulos:", chave_secreta: bytes = None):
        self.cliente_redis = redis.Redis(host='localhost', port=6379, db=0)
        self.prefixo = prefixo_redis
        self.chave_secreta = chave_secreta or b'chave-secreta-producao'
        self.cache_assinaturas = {}
        self.log_auditoria = []

    def find_spec(self, nome_completo: str, caminho, objetivo=None):
        """
        Primeira camada: validação de nomes e existência.
        """
        if not self._validar_nome_modulo(nome_completo):
            self._registrar_auditoria('NEGADO', nome_completo, 'Nome inválido ou não permitido')
            return None

        chave_redis = f"{self.prefixo}{nome_completo}"

        if not self.cliente_redis.exists(chave_redis):
            return None

        self._registrar_auditoria('TENTATIVA', nome_completo, 'Módulo encontrado')

        spec = importlib.util.spec_from_loader(
            nome_completo,
            self,
            origin=f"redis://{chave_redis}"
        )
        return spec

    def create_module(self, spec):
        return None

    def exec_module(self, modulo):
        """
        Executa o módulo após todas as validações de segurança.
        """
        nome_modulo = modulo.__name__
        chave_redis = f"{self.prefixo}{nome_modulo}"

        try:
            dados_modulo = self.cliente_redis.hgetall(chave_redis)
            codigo_fonte = dados_modulo[b'codigo'].decode('utf-8')
            assinatura_esperada = dados_modulo.get(b'assinatura', b'').decode('utf-8')

            if not self._verificar_assinatura(codigo_fonte, assinatura_esperada):
                raise SecurityError(f"Assinatura inválida para módulo {nome_modulo}")

            if not self._validar_codigo_seguro(codigo_fonte, nome_modulo):
                raise SecurityError(f"Código suspeito detectado em {nome_modulo}")

            namespace_restrito = self._criar_sandbox(modulo)

            exec(codigo_fonte, namespace_restrito)

            modulo.__dict__.update(namespace_restrito)
            modulo.__file__ = f"<redis:{chave_redis}>"
            modulo.__loader__ = self

            self._registrar_auditoria('SUCESSO', nome_modulo, 'Módulo carregado com segurança')
            logger.info(f"Módulo {nome_modulo} carregado com sucesso")

        except Exception as e:
            self._registrar_auditoria('ERRO', nome_modulo, str(e))
            logger.error(f"Erro ao carregar módulo {nome_modulo}: {e}")
            raise

    def _validar_nome_modulo(self, nome: str) -> bool:
        """
        Valida o nome do módulo contra ataques de path traversal
        e verifica whitelist.
        """
        if any(char in nome for char in ['..', '/', '\\', '"', "'"]):
            logger.warning(f"Nome de módulo suspeito detectado: {nome}")
            return False

        if nome not in self.MODULOS_PERMITIDOS:
            logger.warning(f"Módulo {nome} não está na whitelist")
            return False

        return True

    def _verificar_assinatura(self, codigo_fonte: str, assinatura_esperada: str) -> bool:
        """
        Verifica a assinatura HMAC do código fonte.
        """
        if not assinatura_esperada:
            logger.warning("Módulo sem assinatura")
            return False

        assinatura_calculada = hmac.new(
            self.chave_secreta,
            codigo_fonte.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(assinatura_calculada, assinatura_esperada)

    def _validar_codigo_seguro(self, codigo_fonte: str, nome_modulo: str) -> bool:
        """
        Analisa o AST do código para detectar padrões perigosos.
        """
        try:
            arvore = ast.parse(codigo_fonte)
        except SyntaxError as e:
            logger.error(f"Erro de sintaxe em {nome_modulo}: {e}")
            return False

        validador = ValidadorAST(nome_modulo)
        validador.visit(arvore)

        if validador.violacoes:
            logger.error(f"Violações de segurança em {nome_modulo}: {validador.violacoes}")
            return False

        return True

    def _criar_sandbox(self, modulo) -> Dict:
        """
        Cria um namespace restrito para execução segura.
        """
        namespace = {
            '__name__': modulo.__name__,
            '__doc__': None,
            '__package__': modulo.__package__,
            '__loader__': self,
            '__spec__': modulo.__spec__,
            '__builtins__': self._criar_builtins_seguros(),
        }

        return namespace

    def _criar_builtins_seguros(self) -> Dict:
        """
        Retorna um conjunto limitado de builtins seguros.
        """
        builtins_seguros = {
            'True': True,
            'False': False,
            'None': None,
            'int': int,
            'float': float,
            'str': str,
            'list': list,
            'dict': dict,
            'tuple': tuple,
            'set': set,
            'len': len,
            'range': range,
            'enumerate': enumerate,
            'zip': zip,
            'map': map,
            'filter': filter,
            'sum': sum,
            'min': min,
            'max': max,
            'abs': abs,
            'round': round,
            'sorted': sorted,
            'print': self._print_seguro,
        }

        return builtins_seguros

    def _print_seguro(self, *args, **kwargs):
        """
        Versão segura de print que registra saídas.
        """
        mensagem = ' '.join(str(arg) for arg in args)
        logger.debug(f"Print do módulo: {mensagem}")
        print(*args, **kwargs)

    def _registrar_auditoria(self, tipo: str, modulo: str, detalhes: str):
        """
        Registra eventos de segurança para auditoria.
        """
        evento = {
            'timestamp': datetime.now().isoformat(),
            'tipo': tipo,
            'modulo': modulo,
            'detalhes': detalhes
        }

        self.log_auditoria.append(evento)

        chave_log = f"auditoria:imports:{datetime.now().strftime('%Y-%m-%d')}"
        self.cliente_redis.rpush(chave_log, json.dumps(evento))
        self.cliente_redis.expire(chave_log, 30 * 86400)

    def obter_relatorio_auditoria(self, data: Optional[str] = None) -> list:
        """
        Recupera logs de auditoria do Redis.
        """
        if not data:
            data = datetime.now().strftime('%Y-%m-%d')

        chave_log = f"auditoria:imports:{data}"
        logs_raw = self.cliente_redis.lrange(chave_log, 0, -1)

        return [json.loads(log) for log in logs_raw]


class ValidadorAST(ast.NodeVisitor):
    """
    Visitor de AST que detecta padrões de código perigosos.
    """

    def __init__(self, nome_modulo: str):
        self.nome_modulo = nome_modulo
        self.violacoes = []

    def visit_Call(self, node):
        """
        Verifica chamadas de funções proibidas.
        """
        if isinstance(node.func, ast.Name):
            if node.func.id in ImportadorSeguro.COMANDOS_PROIBIDOS:
                self.violacoes.append(
                    f"Função proibida '{node.func.id}' na linha {node.lineno}"
                )

        self.generic_visit(node)

    def visit_Import(self, node):
        """
        Verifica imports de módulos do sistema proibidos.
        """
        for alias in node.names:
            if alias.name in ImportadorSeguro.MODULOS_SISTEMA_PROIBIDOS:
                self.violacoes.append(
                    f"Import proibido '{alias.name}' na linha {node.lineno}"
                )

        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        """
        Verifica imports from de módulos proibidos.
        """
        if node.module in ImportadorSeguro.MODULOS_SISTEMA_PROIBIDOS:
            self.violacoes.append(
                f"Import from proibido '{node.module}' na linha {node.lineno}"
            )

        self.generic_visit(node)

    def visit_Attribute(self, node):
        """
        Detecta acesso a atributos sensíveis como __dict__, __globals__.
        """
        atributos_perigosos = {'__dict__', '__globals__', '__code__', '__class__'}

        if isinstance(node.attr, str) and node.attr in atributos_perigosos:
            self.violacoes.append(
                f"Acesso ao atributo perigoso '{node.attr}' na linha {node.lineno}"
            )

        self.generic_visit(node)


class GerenciadorModulosSeguro:
    """
    Interface de alto nível para gerenciar módulos com segurança.
    """

    def __init__(self, chave_secreta: bytes):
        self.importador = ImportadorSeguro(chave_secreta=chave_secreta)

    def instalar_importador(self):
        """
        Instala o importador seguro no sistema.
        """
        if self.importador not in sys.meta_path:
            sys.meta_path.insert(0, self.importador)
            logger.info("Importador seguro instalado")

    def armazenar_modulo(self, nome_modulo: str, codigo_fonte: str) -> bool:
        """
        Armazena módulo no Redis com assinatura de segurança.
        """
        if nome_modulo not in ImportadorSeguro.MODULOS_PERMITIDOS:
            logger.error(f"Módulo {nome_modulo} não está na whitelist")
            return False

        try:
            arvore = ast.parse(codigo_fonte)
            validador = ValidadorAST(nome_modulo)
            validador.visit(arvore)

            if validador.violacoes:
                logger.error(f"Código contém violações: {validador.violacoes}")
                return False
        except SyntaxError as e:
            logger.error(f"Erro de sintaxe: {e}")
            return False

        assinatura = hmac.new(
            self.importador.chave_secreta,
            codigo_fonte.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        chave = f"{self.importador.prefixo}{nome_modulo}"
        self.importador.cliente_redis.hset(
            chave,
            mapping={
                'codigo': codigo_fonte,
                'assinatura': assinatura,
                'timestamp': datetime.now().isoformat()
            }
        )

        if nome_modulo in sys.modules:
            del sys.modules[nome_modulo]

        logger.info(f"Módulo {nome_modulo} armazenado com segurança")
        return True

    def remover_modulo(self, nome_modulo: str):
        """
        Remove módulo do Redis e do cache do Python.
        """
        chave = f"{self.importador.prefixo}{nome_modulo}"
        self.importador.cliente_redis.delete(chave)

        if nome_modulo in sys.modules:
            del sys.modules[nome_modulo]

        logger.info(f"Módulo {nome_modulo} removido")

    def listar_modulos(self) -> list:
        """
        Lista todos os módulos armazenados.
        """
        padrao = f"{self.importador.prefixo}*"
        chaves = self.importador.cliente_redis.keys(padrao)

        modulos = []
        for chave in chaves:
            nome = chave.decode('utf-8').replace(self.importador.prefixo, '')
            dados = self.importador.cliente_redis.hgetall(chave)

            modulos.append({
                'nome': nome,
                'timestamp': dados.get(b'timestamp', b'').decode('utf-8'),
                'tamanho': len(dados.get(b'codigo', b''))
            })

        return modulos

    def gerar_relatorio_seguranca(self, data: Optional[str] = None) -> Dict:
        """
        Gera relatório consolidado de segurança.
        """
        logs = self.importador.obter_relatorio_auditoria(data)

        relatorio = {
            'data': data or datetime.now().strftime('%Y-%m-%d'),
            'total_tentativas': len(logs),
            'sucessos': sum(1 for log in logs if log['tipo'] == 'SUCESSO'),
            'negados': sum(1 for log in logs if log['tipo'] == 'NEGADO'),
            'erros': sum(1 for log in logs if log['tipo'] == 'ERRO'),
            'modulos_acessados': list(set(log['modulo'] for log in logs)),
            'eventos': logs
        }

        return relatorio


if __name__ == "__main__":
    chave_secreta = b'minha-chave-secreta-super-segura'
    gerenciador = GerenciadorModulosSeguro(chave_secreta)
    gerenciador.instalar_importador()

    codigo_seguro = '''
def processar_dados(valores):
    """Função segura para processamento de dados."""
    return [v * 2 for v in valores if isinstance(v, (int, float))]

def validar_entrada(dado):
    """Valida entrada de forma segura."""
    if not isinstance(dado, dict):
        return False
    return 'id' in dado and 'valor' in dado

CONSTANTE_MAXIMA = 1000
'''

    if gerenciador.armazenar_modulo('modulo_confiavel', codigo_seguro):
        print("Módulo armazenado com sucesso")

        import modulo_confiavel

        resultado = modulo_confiavel.processar_dados([1, 2, 3, 4, 5])
        print(f"Resultado: {resultado}")

        print("\nMódulos disponíveis:")
        for modulo in gerenciador.listar_modulos():
            print(f"  - {modulo['nome']} ({modulo['tamanho']} bytes)")

        print("\nRelatório de segurança:")
        relatorio = gerenciador.gerar_relatorio_seguranca()
        print(f"  Total de tentativas: {relatorio['total_tentativas']}")
        print(f"  Sucessos: {relatorio['sucessos']}")
        print(f"  Negados: {relatorio['negados']}")