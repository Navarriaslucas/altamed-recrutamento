import re
from datetime import date, datetime

from db import execute_one

# =============================================================================
# VALIDAÇÃO DO USUÁRIO DO PAINEL (Capítulo 14)
# =============================================================================
# Uma função por campo. Cada uma devolve a mensagem de erro ou None.
# A validar_usuario() chama todas na ordem do formulário e junta os erros numa lista.
#
# id_usuario = 0 no cadastro. Na edição, é o código de quem está sendo alterado:
# assim a busca de e-mail ou CPF repetido não acusa o próprio usuário.

# Regra da empresa: só e-mails corporativos acessam o painel
DOMINIO = '@grupoaltamed.com.br'

# Siglas dos estados, usadas no <select> e na validação
UFS = ['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA',
       'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO']


# -----------------------------------------------------------------------------
# Funções auxiliares: limpam e formatam os campos antes de gravar
# -----------------------------------------------------------------------------

def so_digitos(texto):
    """'(14) 99999-0000' vira '14999990000'."""
    return re.sub(r'\D', '', texto or '')


def formatar_celular(celular):
    numeros = so_digitos(celular)
    if not numeros:
        return None
    if len(numeros) == 11:
        return f'({numeros[:2]}) {numeros[2:7]}-{numeros[7:]}'
    return f'({numeros[:2]}) {numeros[2:6]}-{numeros[6:]}'


def formatar_cpf(cpf):
    numeros = so_digitos(cpf)
    if not numeros:
        return None
    return f'{numeros[:3]}.{numeros[3:6]}.{numeros[6:9]}-{numeros[9:]}'


def formatar_cep(cep):
    numeros = so_digitos(cep)
    if not numeros:
        return None
    return f'{numeros[:5]}-{numeros[5:]}'


def calcular_digito_cpf(digitos, quantidade):
    """Calcula um dígito verificador do CPF a partir dos primeiros `quantidade` números.
    Pesos decrescentes (10, 9, 8... ou 11, 10, 9...), soma, x10, resto de 11 (10 vira 0)."""
    soma = 0
    peso = quantidade + 1
    for numero in digitos[:quantidade]:
        soma += int(numero) * peso
        peso -= 1
    resto = (soma * 10) % 11
    return 0 if resto == 10 else resto


# -----------------------------------------------------------------------------
# Uma validação por campo
# -----------------------------------------------------------------------------

def validar_nome(nome):
    if not nome:
        return 'Informe o nome do usuário.'
    if len(nome) < 3:
        return 'O nome deve ter pelo menos 3 caracteres.'
    if len(nome) > 255:
        return 'O nome deve ter no máximo 255 caracteres.'
    return None


def validar_email(email, id_usuario=0):
    if not email:
        return 'Informe o e-mail.'
    if len(email) > 255:
        return 'O e-mail deve ter no máximo 255 caracteres.'
    if ' ' in email or email.count('@') != 1:
        return 'Informe um e-mail válido, por exemplo nome@grupoaltamed.com.br.'
    if not email.endswith(DOMINIO) or email == DOMINIO:
        return f'Use um e-mail corporativo {DOMINIO}.'

    repetido = execute_one(
        'SELECT id_usuario FROM usuarios WHERE email = %s AND id_usuario <> %s',
        (email, id_usuario),
    )
    if repetido:
        return 'Já existe um usuário com este e-mail.'
    return None


def validar_senha(senha, confirmacao):
    if len(senha) < 8:
        return 'A senha deve ter pelo menos 8 caracteres.'
    if len(senha) > 128:
        return 'A senha deve ter no máximo 128 caracteres.'
    tem_letra = any(caractere.isalpha() for caractere in senha)
    tem_numero = any(caractere.isdigit() for caractere in senha)
    if not tem_letra or not tem_numero:
        return 'A senha deve ter letras e números.'
    if senha != confirmacao:
        return 'A confirmação da senha não confere.'
    return None


def validar_perfil_id(perfil_id):
    # O <select> manda texto: converte para número e confere se o perfil existe mesmo
    try:
        codigo = int(perfil_id)
    except (TypeError, ValueError):
        return 'Selecione um perfil.'
    if execute_one('SELECT id_perfil FROM perfis WHERE id_perfil = %s', (codigo,)) is None:
        return 'Selecione um perfil válido.'
    return None


def validar_celular(celular):
    if celular and len(so_digitos(celular)) not in (10, 11):
        return 'Informe o celular com DDD, com 10 ou 11 dígitos.'
    return None


def validar_cpf(cpf, id_usuario=0):
    if not cpf:
        return None  # campo opcional

    numeros = so_digitos(cpf)
    if len(numeros) != 11:
        return 'O CPF deve ter 11 dígitos.'
    # 111.111.111-11, 222.222.222-22... passam na conta, mas não são CPFs válidos
    if numeros == numeros[0] * 11:
        return 'Informe um CPF válido.'
    # Confere os dois dígitos verificadores (10º e 11º números)
    primeiro_ok = calcular_digito_cpf(numeros, 9) == int(numeros[9])
    segundo_ok = calcular_digito_cpf(numeros, 10) == int(numeros[10])
    if not primeiro_ok or not segundo_ok:
        return 'Informe um CPF válido.'

    # Compara no mesmo formato em que o CPF fica gravado (000.000.000-00)
    repetido = execute_one(
        'SELECT id_usuario FROM usuarios WHERE cpf = %s AND id_usuario <> %s',
        (formatar_cpf(cpf), id_usuario),
    )
    if repetido:
        return 'Já existe um usuário com este CPF.'
    return None


def validar_data_nascimento(texto):
    if not texto:
        return None
    try:
        data = datetime.strptime(texto, '%Y-%m-%d').date()
    except ValueError:
        return 'Informe uma data de nascimento válida.'
    if data > date.today():
        return 'A data de nascimento não pode estar no futuro.'
    if data.year < 1900:
        return 'A data de nascimento deve ser a partir de 1900.'
    return None


def validar_cep(cep):
    if cep and len(so_digitos(cep)) != 8:
        return 'Informe um CEP com 8 dígitos.'
    return None


def validar_estado(estado):
    if estado and estado not in UFS:
        return 'Selecione um estado válido.'
    return None


def validar_tamanho(valor, rotulo, maximo):
    if valor and len(valor) > maximo:
        return f'O campo {rotulo} deve ter no máximo {maximo} caracteres.'
    return None


# -----------------------------------------------------------------------------
# Função principal
# -----------------------------------------------------------------------------

def validar_usuario(dados, id_usuario=0):
    """Valida o formulário inteiro. No cadastro a senha é obrigatória;
    na edição, senha em branco mantém a atual."""
    erros = [
        validar_nome(dados['nome']),
        validar_email(dados['email'], id_usuario),
    ]

    if id_usuario == 0 or dados['senha'] or dados['confirmacao']:
        erros.append(validar_senha(dados['senha'], dados['confirmacao']))

    erros += [
        validar_perfil_id(dados['perfil_id']),
        validar_celular(dados['celular']),
        validar_data_nascimento(dados['data_nascimento']),
        validar_cpf(dados['cpf'], id_usuario),
        validar_cep(dados['cep']),
        validar_tamanho(dados['endereco'], 'endereço', 255),
        validar_tamanho(dados['numero'], 'número', 20),
        validar_tamanho(dados['complemento'], 'complemento', 100),
        validar_tamanho(dados['cidade'], 'cidade', 100),
        validar_estado(dados['estado']),
    ]

    # Tira os None: sobra só a lista de mensagens de erro
    return [erro for erro in erros if erro]
