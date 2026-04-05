from typing import Any, Dict, List, Tuple, Optional, Callable
from abc import ABC, abstractmethod


class Campo(ABC):
    """
    Classe base abstrata para todos os campos de validação.
    """

    def __init__(self, obrigatorio: bool = False,
                 rotulo: str = None,
                 mensagem_erro: str = None,
                 validadores_customizados: List[Callable] = None):
        self.obrigatorio = obrigatorio
        self.rotulo = rotulo
        self.mensagem_erro = mensagem_erro
        self.validadores_customizados = validadores_customizados or []
        self.nome_campo = None

    def __set_name__(self, classe, nome):
        """
        Chamado automaticamente quando o campo é atribuído a uma classe.
        Permite que o campo saiba seu próprio nome.
        """
        self.nome_campo = nome
        if self.rotulo is None:
            self.rotulo = nome.replace('_', ' ').title()

    @abstractmethod
    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        """
        Valida o tipo e regras específicas do campo.
        Deve ser implementado por subclasses.
        """
        pass

    def validar(self, valor: Any) -> Tuple[bool, Optional[str]]:
        """
        Executa validação completa do campo.
        Retorna (True, None) se válido ou (False, mensagem_erro) se inválido.
        """
        if self.obrigatorio and (valor is None or valor == ''):
            return False, self.mensagem_erro or f"{self.rotulo} é obrigatório"

        if valor is None or valor == '':
            return True, None

        valido, erro = self.validar_tipo(valor)
        if not valido:
            return False, self.mensagem_erro or erro

        for validador in self.validadores_customizados:
            valido, erro = validador(valor, self.nome_campo)
            if not valido:
                return False, erro

        return True, None


class CampoTexto(Campo):
    """
    Campo de texto com validação de comprimento.
    """

    def __init__(self, min_tamanho: int = 0, max_tamanho: int = None, **kwargs):
        super().__init__(**kwargs)
        self.min_tamanho = min_tamanho
        self.max_tamanho = max_tamanho

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        if not isinstance(valor, str):
            return False, f"{self.rotulo} deve ser texto"

        tamanho = len(valor)

        if tamanho < self.min_tamanho:
            return False, f"{self.rotulo} deve ter no mínimo {self.min_tamanho} caracteres"

        if self.max_tamanho is not None and tamanho > self.max_tamanho:
            return False, f"{self.rotulo} deve ter no máximo {self.max_tamanho} caracteres"

        return True, None


class CampoInteiro(Campo):
    """
    Campo numérico inteiro com validação de range.
    """

    def __init__(self, min_valor: int = None, max_valor: int = None, **kwargs):
        super().__init__(**kwargs)
        self.min_valor = min_valor
        self.max_valor = max_valor

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        try:
            valor_int = int(valor)
        except (ValueError, TypeError):
            return False, f"{self.rotulo} deve ser um número inteiro"

        if self.min_valor is not None and valor_int < self.min_valor:
            return False, f"{self.rotulo} deve ser no mínimo {self.min_valor}"

        if self.max_valor is not None and valor_int > self.max_valor:
            return False, f"{self.rotulo} deve ser no máximo {self.max_valor}"

        return True, None


class CampoDecimal(Campo):
    """
    Campo numérico decimal com validação de precisão e range.
    """

    def __init__(self, min_valor: float = None, max_valor: float = None,
                 casas_decimais: int = 2, **kwargs):
        super().__init__(**kwargs)
        self.min_valor = min_valor
        self.max_valor = max_valor
        self.casas_decimais = casas_decimais

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        try:
            valor_float = float(valor)
        except (ValueError, TypeError):
            return False, f"{self.rotulo} deve ser um número"

        if self.min_valor is not None and valor_float < self.min_valor:
            return False, f"{self.rotulo} deve ser no mínimo {self.min_valor}"

        if self.max_valor is not None and valor_float > self.max_valor:
            return False, f"{self.rotulo} deve ser no máximo {self.max_valor}"

        return True, None


class CampoEmail(CampoTexto):
    """
    Campo de email com validação básica de formato.
    """

    def __init__(self, **kwargs):
        super().__init__(max_tamanho=255, **kwargs)

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        valido, erro = super().validar_tipo(valor)
        if not valido:
            return valido, erro

        if '@' not in valor or '.' not in valor.split('@')[-1]:
            return False, f"{self.rotulo} deve ser um email válido"

        return True, None


class CampoCPF(Campo):
    """
    Campo de CPF com validação de formato e dígitos verificadores.
    """

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        cpf = str(valor).replace('.', '').replace('-', '').replace(' ', '')

        if len(cpf) != 11:
            return False, f"{self.rotulo} deve ter 11 dígitos"

        if not cpf.isdigit():
            return False, f"{self.rotulo} deve conter apenas números"

        if cpf == cpf[0] * 11:
            return False, f"{self.rotulo} inválido"

        soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
        digito1 = (soma * 10 % 11) % 10

        if int(cpf[9]) != digito1:
            return False, f"{self.rotulo} inválido"

        soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
        digito2 = (soma * 10 % 11) % 10

        if int(cpf[10]) != digito2:
            return False, f"{self.rotulo} inválido"

        return True, None


class CampoTelefone(Campo):
    """
    Campo de telefone brasileiro com validação de formato.
    """

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        telefone = str(valor).replace('(', '').replace(')', '').replace('-', '').replace(' ', '')

        if not telefone.isdigit():
            return False, f"{self.rotulo} deve conter apenas números"

        if len(telefone) not in [10, 11]:
            return False, f"{self.rotulo} deve ter 10 ou 11 dígitos"

        return True, None


class CampoBooleano(Campo):
    """
    Campo booleano que aceita vários formatos.
    """

    VALORES_VERDADEIROS = {True, 'true', 'True', '1', 1, 'sim', 'Sim', 'yes', 'Yes'}
    VALORES_FALSOS = {False, 'false', 'False', '0', 0, 'não', 'Não', 'no', 'No'}

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        if valor not in self.VALORES_VERDADEIROS and valor not in self.VALORES_FALSOS:
            return False, f"{self.rotulo} deve ser verdadeiro ou falso"

        return True, None


class CampoEscolha(Campo):
    """
    Campo com escolhas limitadas (select/dropdown).
    """

    def __init__(self, opcoes: List[Any], **kwargs):
        super().__init__(**kwargs)
        self.opcoes = opcoes

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        if valor not in self.opcoes:
            opcoes_str = ', '.join(str(op) for op in self.opcoes)
            return False, f"{self.rotulo} deve ser uma das opções: {opcoes_str}"

        return True, None


class CampoLista(Campo):
    """
    Campo que aceita uma lista de valores.
    """

    def __init__(self, min_itens: int = 0, max_itens: int = None,
                 tipo_item: type = None, **kwargs):
        super().__init__(**kwargs)
        self.min_itens = min_itens
        self.max_itens = max_itens
        self.tipo_item = tipo_item

    def validar_tipo(self, valor: Any) -> Tuple[bool, Optional[str]]:
        if not isinstance(valor, (list, tuple)):
            return False, f"{self.rotulo} deve ser uma lista"

        if len(valor) < self.min_itens:
            return False, f"{self.rotulo} deve ter no mínimo {self.min_itens} itens"

        if self.max_itens is not None and len(valor) > self.max_itens:
            return False, f"{self.rotulo} deve ter no máximo {self.max_itens} itens"

        if self.tipo_item is not None:
            for item in valor:
                if not isinstance(item, self.tipo_item):
                    return False, f"Todos os itens de {self.rotulo} devem ser do tipo {self.tipo_item.__name__}"

        return True, None


class MetaFormulario(type):
    """
    Metaclass que transforma campos de classe em sistema de validação.

    Responsabilidades:
    1. Coletar todos os campos definidos na classe
    2. Armazenar em _campos para acesso rápido
    3. Validar estrutura da classe
    4. Preservar ordem de definição dos campos
    """

    def __new__(mcs, nome, bases, namespace):
        campos = {}

        for chave, valor in namespace.items():
            if isinstance(valor, Campo):
                campos[chave] = valor

        namespace['_campos'] = campos

        classe = super().__new__(mcs, nome, bases, namespace)

        if bases and nome != 'Formulario':
            if not campos:
                import warnings
                warnings.warn(
                    f"Formulário '{nome}' não define nenhum campo. "
                    "Isso provavelmente é um erro.",
                    UserWarning,
                    stacklevel=2
                )

        return classe


class Formulario(metaclass=MetaFormulario):
    """
    Classe base para formulários com validação automática.
    """

    def __init__(self, dados: Dict[str, Any] = None):
        self.dados_brutos = dados or {}
        self.erros = {}
        self._validado = False

    def validar(self) -> bool:
        """
        Valida todos os campos do formulário.
        Retorna True se todos os campos são válidos, False caso contrário.
        """
        self.erros = {}
        self._validado = True

        for nome_campo, campo in self._campos.items():
            valor = self.dados_brutos.get(nome_campo)
            valido, erro = campo.validar(valor)

            if not valido:
                self.erros[nome_campo] = erro

        self._executar_validacao_customizada()

        return len(self.erros) == 0

    def _executar_validacao_customizada(self):
        """
        Permite validação customizada que depende de múltiplos campos.
        Sobrescrever em subclasses.
        """
        pass

    def dados_limpos(self) -> Dict[str, Any]:
        """
        Retorna dados validados e limpos.
        Levanta exceção se formulário não foi validado ou contém erros.
        """
        if not self._validado:
            raise RuntimeError(
                "Você deve chamar validar() antes de obter dados limpos."
            )

        if self.erros:
            raise ValueError(
                f"Formulário contém {len(self.erros)} erro(s). "
                f"Campos: {', '.join(self.erros.keys())}"
            )

        limpos = {}
        for nome_campo in self._campos:
            limpos[nome_campo] = self.dados_brutos.get(nome_campo)

        return limpos

    def adicionar_erro(self, campo: str, mensagem: str):
        """
        Adiciona erro customizado a um campo específico.
        """
        self.erros[campo] = mensagem

    def limpar_erros(self):
        """
        Limpa todos os erros de validação.
        """
        self.erros = {}
        self._validado = False

    @classmethod
    def campos_definidos(cls) -> List[str]:
        """
        Retorna lista de nomes de campos definidos no formulário.
        """
        return list(cls._campos.keys())

    @classmethod
    def campo(cls, nome: str) -> Optional[Campo]:
        """
        Retorna o objeto Campo para um campo específico.
        """
        return cls._campos.get(nome)

    def __repr__(self):
        status = "válido" if self._validado and not self.erros else "não validado"
        return f"<{self.__class__.__name__} [{status}] com {len(self._campos)} campos>"


class FormularioCadastro(Formulario):
    """
    Formulário de cadastro de usuário.
    """
    nome_completo = CampoTexto(
        obrigatorio=True,
        min_tamanho=3,
        max_tamanho=100,
        mensagem_erro="Nome completo é obrigatório (3-100 caracteres)"
    )

    email = CampoEmail(
        obrigatorio=True,
        mensagem_erro="Email válido é obrigatório"
    )

    idade = CampoInteiro(
        obrigatorio=True,
        min_valor=18,
        max_valor=120,
        mensagem_erro="Idade deve estar entre 18 e 120"
    )

    telefone = CampoTelefone(
        obrigatorio=False
    )

    aceite_termos = CampoBooleano(
        obrigatorio=True,
        mensagem_erro="Você deve aceitar os termos de uso"
    )

    def _executar_validacao_customizada(self):
        """
        Validação: email deve pertencer a domínio específico.
        """
        email = self.dados_brutos.get('email', '')
        if email and not email.endswith('@empresa.com'):
            self.adicionar_erro('email', 'Email deve ser do domínio @empresa.com')


class FormularioProduto(Formulario):
    """
    Formulário de cadastro de produto.
    """
    nome = CampoTexto(
        obrigatorio=True,
        min_tamanho=3,
        max_tamanho=200
    )

    preco = CampoDecimal(
        obrigatorio=True,
        min_valor=0.01,
        casas_decimais=2,
        mensagem_erro="Preço deve ser maior que zero"
    )

    categoria = CampoEscolha(
        obrigatorio=True,
        opcoes=['Eletrônicos', 'Roupas', 'Alimentos', 'Livros']
    )

    estoque = CampoInteiro(
        obrigatorio=True,
        min_valor=0
    )

    tags = CampoLista(
        obrigatorio=False,
        min_itens=1,
        max_itens=5,
        tipo_item=str
    )

    ativo = CampoBooleano(
        obrigatorio=False
    )


class FormularioEndereco(Formulario):
    """
    Formulário de endereço.
    """
    rua = CampoTexto(obrigatorio=True, min_tamanho=3)
    numero = CampoTexto(obrigatorio=True)
    complemento = CampoTexto(obrigatorio=False)
    bairro = CampoTexto(obrigatorio=True)
    cidade = CampoTexto(obrigatorio=True)
    estado = CampoEscolha(
        obrigatorio=True,
        opcoes=['SP', 'RJ', 'MG', 'RS', 'PR', 'SC', 'BA', 'PE', 'CE']
    )
    cep = CampoTexto(obrigatorio=True, min_tamanho=8, max_tamanho=9)


def validador_senha_forte(valor: str, nome_campo: str) -> Tuple[bool, Optional[str]]:
    """
    Validador para senha forte.
    """
    if len(valor) < 8:
        return False, "Senha deve ter no mínimo 8 caracteres"

    if not any(c.isupper() for c in valor):
        return False, "Senha deve conter ao menos uma letra maiúscula"

    if not any(c.islower() for c in valor):
        return False, "Senha deve conter ao menos uma letra minúscula"

    if not any(c.isdigit() for c in valor):
        return False, "Senha deve conter ao menos um número"

    return True, None


class FormularioRegistro(Formulario):
    """
    Formulário de registro com validador customizado.
    """
    usuario = CampoTexto(
        obrigatorio=True,
        min_tamanho=3,
        max_tamanho=20
    )

    senha = CampoTexto(
        obrigatorio=True,
        validadores_customizados=[validador_senha_forte]
    )

    confirmar_senha = CampoTexto(obrigatorio=True)

    cpf = CampoCPF(obrigatorio=True)

    def _executar_validacao_customizada(self):
        """
        Valida se senha e confirmação são iguais.
        """
        senha = self.dados_brutos.get('senha')
        confirmar = self.dados_brutos.get('confirmar_senha')

        if senha != confirmar:
            self.adicionar_erro('confirmar_senha', 'As senhas não coincidem')


if __name__ == "__main__":
    print("=" * 60)
    print("TESTE 1: Formulário de Cadastro - Dados Válidos")
    print("=" * 60)

    dados_validos = {
        'nome_completo': 'João Silva',
        'email': 'joao@empresa.com',
        'idade': 30,
        'telefone': '(11) 98765-4321',
        'aceite_termos': True
    }

    form1 = FormularioCadastro(dados_validos)

    if form1.validar():
        print("Formulário válido!")
        print(f"Dados limpos: {form1.dados_limpos()}")
    else:
        print("✗ Erros encontrados:")
        for campo, erro in form1.erros.items():
            print(f"  - {campo}: {erro}")

    print("\n" + "=" * 60)
    print("TESTE 2: Formulário de Cadastro - Dados Inválidos")
    print("=" * 60)

    dados_invalidos = {
        'nome_completo': 'Ab',
        'email': 'email-invalido',
        'idade': 15,
        'telefone': '123',
        'aceite_termos': False
    }

    form2 = FormularioCadastro(dados_invalidos)

    if not form2.validar():
        print("Erros de validação detectados:")
        for campo, erro in form2.erros.items():
            print(f"  - {campo}: {erro}")

    print("\n" + "=" * 60)
    print("TESTE 3: Formulário de Produto")
    print("=" * 60)

    dados_produto = {
        'nome': 'Notebook Dell',
        'preco': 3500.99,
        'categoria': 'Eletrônicos',
        'estoque': 10,
        'tags': ['notebook', 'dell', 'i7'],
        'ativo': True
    }

    form3 = FormularioProduto(dados_produto)

    if form3.validar():
        print("Produto válido!")
        print(f"Dados: {form3.dados_limpos()}")

    print("\n" + "=" * 60)
    print("TESTE 4: Formulário de Registro com Senha")
    print("=" * 60)

    dados_registro = {
        'usuario': 'joaosilva',
        'senha': 'Senha123',
        'confirmar_senha': 'Senha123',
        'cpf': '123.456.789-09'
    }

    form4 = FormularioRegistro(dados_registro)

    if form4.validar():
        print("Registro válido!")
    else:
        print("Erros:")
        for campo, erro in form4.erros.items():
            print(f"  - {campo}: {erro}")

    print("\n" + "=" * 60)
    print("TESTE 5: Listagem de Campos")
    print("=" * 60)

    print(f"Campos do FormularioCadastro: {FormularioCadastro.campos_definidos()}")
    print(f"Campos do FormularioProduto: {FormularioProduto.campos_definidos()}")

    print("\n" + "=" * 60)
    print("TESTE 6: Campos Obrigatórios Ausentes")
    print("=" * 60)

    form5 = FormularioCadastro({})

    if not form5.validar():
        print("Campos obrigatórios ausentes:")
        for campo, erro in form5.erros.items():
            print(f"  - {campo}: {erro}")