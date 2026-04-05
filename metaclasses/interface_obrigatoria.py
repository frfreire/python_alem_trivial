from abc import abstractmethod
from typing import List, Set, Dict, Any, Callable
import inspect


class InterfaceObrigatoria(type):
    """
    Metaclass que força implementação de métodos obrigatórios.

    Valida em tempo de definição da classe se todos os métodos
    obrigatórios foram implementados.
    """

    def __new__(mcs, nome, bases, namespace):
        classe = super().__new__(mcs, nome, bases, namespace)

        for base in bases:
            if hasattr(base, '_metodos_obrigatorios'):
                mcs._validar_implementacao(classe, base, namespace)

        return classe

    @staticmethod
    def _validar_implementacao(classe, interface, namespace):
        """
        Valida se a classe implementa todos os métodos obrigatórios.
        """
        metodos_faltando = []
        metodos_invalidos = []

        for nome_metodo in interface._metodos_obrigatorios:
            if nome_metodo not in namespace:
                metodos_faltando.append(nome_metodo)
                continue

            atributo = namespace[nome_metodo]

            if not callable(atributo):
                metodos_invalidos.append(
                    f"{nome_metodo} deve ser um método, mas é {type(atributo).__name__}"
                )
                continue

            if hasattr(interface, nome_metodo):
                metodo_base = getattr(interface, nome_metodo)
                if hasattr(metodo_base, '_assinatura_obrigatoria'):
                    assinatura_esperada = metodo_base._assinatura_obrigatoria
                    assinatura_implementada = inspect.signature(atributo)

                    if str(assinatura_esperada) != str(assinatura_implementada):
                        metodos_invalidos.append(
                            f"{nome_metodo} tem assinatura incorreta. "
                            f"Esperado: {assinatura_esperada}, "
                            f"Encontrado: {assinatura_implementada}"
                        )

        if metodos_faltando:
            raise TypeError(
                f"Classe '{classe.__name__}' não implementa método(s) obrigatório(s) "
                f"da interface '{interface.__name__}': {', '.join(metodos_faltando)}"
            )

        if metodos_invalidos:
            raise TypeError(
                f"Classe '{classe.__name__}' tem implementação incorreta:\n" +
                "\n".join(f"  - {erro}" for erro in metodos_invalidos)
            )


def metodo_obrigatorio(func):
    """
    Decorator para marcar métodos como obrigatórios e preservar assinatura.
    """
    func._assinatura_obrigatoria = inspect.signature(func)
    return func


class Repositorio(metaclass=InterfaceObrigatoria):
    """
    Interface para repositórios de dados.
    Define contrato para operações CRUD básicas.
    """
    _metodos_obrigatorios = ['buscar', 'buscar_todos', 'salvar', 'atualizar', 'deletar']

    @metodo_obrigatorio
    def buscar(self, id: int):
        """Busca um registro por ID."""
        pass

    @metodo_obrigatorio
    def buscar_todos(self) -> List[Any]:
        """Retorna todos os registros."""
        pass

    @metodo_obrigatorio
    def salvar(self, entidade: Any) -> int:
        """Salva uma nova entidade e retorna o ID."""
        pass

    @metodo_obrigatorio
    def atualizar(self, id: int, entidade: Any) -> bool:
        """Atualiza uma entidade existente."""
        pass

    @metodo_obrigatorio
    def deletar(self, id: int) -> bool:
        """Deleta uma entidade por ID."""
        pass


class Validador(metaclass=InterfaceObrigatoria):
    """
    Interface para validadores de dados.
    """
    _metodos_obrigatorios = ['validar']

    @metodo_obrigatorio
    def validar(self, dados: Dict[str, Any]) -> bool:
        """Valida dados e retorna True se válidos."""
        pass


class ServicoNotificacao(metaclass=InterfaceObrigatoria):
    """
    Interface para serviços de notificação.
    """
    _metodos_obrigatorios = ['enviar', 'validar_destinatario', 'obter_status']

    @metodo_obrigatorio
    def enviar(self, destinatario: str, mensagem: str) -> bool:
        """Envia notificação para destinatário."""
        pass

    @metodo_obrigatorio
    def validar_destinatario(self, destinatario: str) -> bool:
        """Valida se destinatário é válido."""
        pass

    @metodo_obrigatorio
    def obter_status(self, id_notificacao: str) -> str:
        """Obtém status de uma notificação enviada."""
        pass


class Processador(metaclass=InterfaceObrigatoria):
    """
    Interface para processadores de dados.
    """
    _metodos_obrigatorios = ['processar', 'pode_processar', 'limpar']

    @metodo_obrigatorio
    def processar(self, dados: Any) -> Any:
        """Processa dados e retorna resultado."""
        pass

    @metodo_obrigatorio
    def pode_processar(self, dados: Any) -> bool:
        """Verifica se pode processar os dados."""
        pass

    @metodo_obrigatorio
    def limpar(self) -> None:
        """Limpa recursos após processamento."""
        pass


class RepositorioUsuario(Repositorio):
    """
    Implementação da interface Repositorio.
    """

    def __init__(self):
        self.usuarios = {}
        self.proximo_id = 1

    def buscar(self, id: int):
        return self.usuarios.get(id)

    def buscar_todos(self) -> List[Any]:
        return list(self.usuarios.values())

    def salvar(self, entidade: Any) -> int:
        id_usuario = self.proximo_id
        self.usuarios[id_usuario] = entidade
        self.proximo_id += 1
        return id_usuario

    def atualizar(self, id: int, entidade: Any) -> bool:
        if id in self.usuarios:
            self.usuarios[id] = entidade
            return True
        return False

    def deletar(self, id: int) -> bool:
        if id in self.usuarios:
            del self.usuarios[id]
            return True
        return False


class RepositorioProduto(Repositorio):
    """
    Outra Implementação da interface Repositorio.
    """

    def __init__(self):
        self.produtos = []

    def buscar(self, id: int):
        for produto in self.produtos:
            if produto.get('id') == id:
                return produto
        return None

    def buscar_todos(self) -> List[Any]:
        return self.produtos.copy()

    def salvar(self, entidade: Any) -> int:
        novo_id = len(self.produtos) + 1
        entidade['id'] = novo_id
        self.produtos.append(entidade)
        return novo_id

    def atualizar(self, id: int, entidade: Any) -> bool:
        for i, produto in enumerate(self.produtos):
            if produto.get('id') == id:
                entidade['id'] = id
                self.produtos[i] = entidade
                return True
        return False

    def deletar(self, id: int) -> bool:
        for i, produto in enumerate(self.produtos):
            if produto.get('id') == id:
                self.produtos.pop(i)
                return True
        return False


class ValidadorEmail(Validador):
    """
    Implementação da interface Validador.
    """

    def validar(self, dados: Dict[str, Any]) -> bool:
        email = dados.get('email', '')
        return '@' in email and '.' in email.split('@')[-1]


class ValidadorCPF(Validador):
    """
    Implementação da interface Validador.
    """

    def validar(self, dados: Dict[str, Any]) -> bool:
        cpf = str(dados.get('cpf', '')).replace('.', '').replace('-', '')

        if len(cpf) != 11 or not cpf.isdigit():
            return False

        if cpf == cpf[0] * 11:
            return False

        return True


class ServicoEmail(ServicoNotificacao):
    """
    Implementação da interface ServicoNotificacao.
    """

    def __init__(self):
        self.notificacoes_enviadas = {}

    def enviar(self, destinatario: str, mensagem: str) -> bool:
        if not self.validar_destinatario(destinatario):
            return False

        id_notificacao = f"email_{len(self.notificacoes_enviadas) + 1}"
        self.notificacoes_enviadas[id_notificacao] = {
            'destinatario': destinatario,
            'mensagem': mensagem,
            'status': 'enviado'
        }

        print(f"Email enviado para {destinatario}: {mensagem}")
        return True

    def validar_destinatario(self, destinatario: str) -> bool:
        return '@' in destinatario and '.' in destinatario.split('@')[-1]

    def obter_status(self, id_notificacao: str) -> str:
        notificacao = self.notificacoes_enviadas.get(id_notificacao)
        return notificacao['status'] if notificacao else 'não encontrado'


class ServicoSMS(ServicoNotificacao):
    """
    Implementação da interface ServicoNotificacao.
    """

    def __init__(self):
        self.mensagens = {}

    def enviar(self, destinatario: str, mensagem: str) -> bool:
        if not self.validar_destinatario(destinatario):
            return False

        id_msg = f"sms_{len(self.mensagens) + 1}"
        self.mensagens[id_msg] = {
            'telefone': destinatario,
            'mensagem': mensagem,
            'status': 'enviado'
        }

        print(f"SMS enviado para {destinatario}: {mensagem}")
        return True

    def validar_destinatario(self, destinatario: str) -> bool:
        telefone = destinatario.replace('(', '').replace(')', '').replace('-', '').replace(' ', '')
        return telefone.isdigit() and len(telefone) in [10, 11]

    def obter_status(self, id_notificacao: str) -> str:
        msg = self.mensagens.get(id_notificacao)
        return msg['status'] if msg else 'não encontrado'


class ProcessadorImagem(Processador):
    """
    Implementação da interface Processador.
    """

    def __init__(self):
        self.arquivos_temporarios = []

    def processar(self, dados: Any) -> Any:
        if not self.pode_processar(dados):
            raise ValueError("Não é possível processar estes dados")

        print(f"Processando imagem: {dados}")
        resultado = f"processado_{dados}"
        self.arquivos_temporarios.append(resultado)

        return resultado

    def pode_processar(self, dados: Any) -> bool:
        if not isinstance(dados, str):
            return False
        return dados.endswith(('.jpg', '.png', '.gif'))

    def limpar(self) -> None:
        print(f"Limpando {len(self.arquivos_temporarios)} arquivos temporários")
        self.arquivos_temporarios.clear()


class ProcessadorVideo(Processador):
    """
    Implementação da interface Processador.
    """

    def __init__(self):
        self.cache = {}

    def processar(self, dados: Any) -> Any:
        if not self.pode_processar(dados):
            raise ValueError("Formato de vídeo não suportado")

        print(f"Processando vídeo: {dados}")
        return f"video_processado_{dados}"

    def pode_processar(self, dados: Any) -> bool:
        if not isinstance(dados, str):
            return False
        return dados.endswith(('.mp4', '.avi', '.mkv'))

    def limpar(self) -> None:
        print("Limpando cache de vídeos")
        self.cache.clear()


def testar_implementacoes_corretas():

    print("=" * 70)
    print("Testando implementaçoes")
    print("=" * 70)

    print("\n1. Testando RepositorioUsuario:")
    repo_usuario = RepositorioUsuario()
    id1 = repo_usuario.salvar({'nome': 'João', 'email': 'joao@muitomandrake.com'})
    id2 = repo_usuario.salvar({'nome': 'Maria', 'email': 'maria@muitomandrake.com'})
    print(f"   Salvos IDs: {id1}, {id2}")
    print(f"   Buscar ID 1: {repo_usuario.buscar(id1)}")
    print(f"   Total: {len(repo_usuario.buscar_todos())} usuários")
    repo_usuario.deletar(id1)
    print(f"   Após deletar ID 1: {len(repo_usuario.buscar_todos())} usuários")

    print("\n2. Testando RepositorioProduto:")
    repo_produto = RepositorioProduto()
    id_prod = repo_produto.salvar({'nome': 'Notebook', 'preco': 3500})
    print(f"   Produto salvo com ID: {id_prod}")
    print(f"   Buscar produto: {repo_produto.buscar(id_prod)}")

    print("\n3. Testando ValidadorEmail:")
    validador_email = ValidadorEmail()
    print(f"   Email válido: {validador_email.validar({'email': 'teste@muitomandrake.com'})}")
    print(f"   Email inválido: {validador_email.validar({'email': 'test-invalido'})}")

    print("\n4. Testando ServicoEmail:")
    servico_email = ServicoEmail()
    servico_email.enviar('usuario@muitomandrake.com', 'Olá, esta é uma notificação!')

    print("\n5. Testando ServicoSMS:")
    servico_sms = ServicoSMS()
    servico_sms.enviar('(61) 98765-4321', 'Código de verificação: 123456')

    print("\n6. Testando ProcessadorImagem:")
    proc_img = ProcessadorImagem()
    print(f"   Pode processar .jpg: {proc_img.pode_processar('foto.jpg')}")
    proc_img.processar('foto.jpg')
    proc_img.limpar()

    print("\n7. Testando ProcessadorVideo:")
    proc_vid = ProcessadorVideo()
    print(f"   Pode processar .mp4: {proc_vid.pode_processar('video.mp4')}")
    proc_vid.processar('video.mp4')
    proc_vid.limpar()


def testar_implementacoes_incorretas():
    """
    Testa detecção de implementações incorretas.
    """
    print("\n" + "=" * 70)
    print("Detecta implementações incorretas")
    print("=" * 70)

    print("\n1. Classe sem método obrigatório:")
    try:
        class RepositorioIncompleto(Repositorio):
            def buscar(self, id: int):
                return None

            def buscar_todos(self) -> List[Any]:
                return []
    except TypeError as e:
        print(f"   Erro detectado: {e}")

    print("\n2. Método obrigatório não é callable:")
    try:
        class ValidadorInvalido(Validador):
            validar = "isso não é uma função"
    except TypeError as e:
        print(f"   Erro detectado: {e}")

    print("\n3. Classe completamente vazia:")
    try:
        class RepositorioVazio(Repositorio):
            pass
    except TypeError as e:
        print(f"   Erro detectado: {e}")

    print("\n4. Implementação parcial:")
    try:
        class ServicoNotificacaoParcial(ServicoNotificacao):
            def enviar(self, destinatario: str, mensagem: str) -> bool:
                return True

            def validar_destinatario(self, destinatario: str) -> bool:
                return True
    except TypeError as e:
        print(f"   Erro detectado: {e}")

    print("\n5. Método com assinatura errada:")
    try:
        class ProcessadorErrado(Processador):
            def processar(self, dados: Any) -> Any:
                return dados

            def pode_processar(self):
                return True

            def limpar(self) -> None:
                pass
    except TypeError as e:
        print(f"   Erro detectado: {e}")


def demonstrar_polimorfismo():
 
    print("\n" + "=" * 70)
    print("Polimorfismo")
    print("=" * 70)

    print("\n1. Lista de repositórios:")
    repositorios = [
        RepositorioUsuario(),
        RepositorioProduto()
    ]

    for i, repo in enumerate(repositorios, 1):
        print(f"   Repositório {i}: {repo.__class__.__name__}")
        id_salvo = repo.salvar({'dados': f'teste_{i}'})
        print(f"     Salvo com ID: {id_salvo}")
        print(f"     Total de registros: {len(repo.buscar_todos())}")

    print("\n2. Lista de validadores:")
    validadores = [
        ValidadorEmail(),
        ValidadorCPF()
    ]

    dados_teste = [
        {'email': 'teste@muitomandrake.com', 'cpf': '123.456.789-09'},
        {'email': 'invalido', 'cpf': '123'}
    ]

    for i, dados in enumerate(dados_teste, 1):
        print(f"\n   Testando dados {i}: {dados}")
        for validador in validadores:
            nome_validador = validador.__class__.__name__
            resultado = validador.validar(dados)
            status = "válido" if resultado else " inválido"
            print(f"     {nome_validador}: {status}")

    print("\n3. Lista de serviços de notificação:")
    servicos = [
        ServicoEmail(),
        ServicoSMS()
    ]

    destinatarios = [
        'usuario@muitomandrake.com',
        '(61) 98765-4321'
    ]

    for servico, destinatario in zip(servicos, destinatarios):
        nome_servico = servico.__class__.__name__
        print(f"\n   {nome_servico}:")
        if servico.validar_destinatario(destinatario):
            servico.enviar(destinatario, 'Mensagem de teste')
            print(f"     Destinatário válido e notificação enviada")
        else:
            print(f"     Destinatário inválido")

    print("\n4. Lista de processadores:")
    processadores = [
        ProcessadorImagem(),
        ProcessadorVideo()
    ]

    arquivos = ['foto.jpg', 'video.mp4', 'documento.pdf']

    for arquivo in arquivos:
        print(f"\n   Processando: {arquivo}")
        for proc in processadores:
            nome_proc = proc.__class__.__name__
            if proc.pode_processar(arquivo):
                resultado = proc.processar(arquivo)
                print(f"     {nome_proc}: processado → {resultado}")
            else:
                print(f"     {nome_proc}: não suportado")


if __name__ == "__main__":
    testar_implementacoes_corretas()
    testar_implementacoes_incorretas()
    demonstrar_polimorfismo()
