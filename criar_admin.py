from getpass import getpass

from mysql.connector import Error
from werkzeug.security import generate_password_hash

from db import execute_insert, execute_one
from validacoes.validacoes_usuario import validar_email, validar_nome, validar_senha

# Cria o primeiro usuário da Gerência. Rode uma vez, depois de importar o banco.sql:
#   python criar_admin.py
# Os demais usuários são cadastrados pelo próprio painel (menu Usuários).
# As senhas não aparecem enquanto você digita.

print('Cadastro do usuário da Gerência')
nome = input('Nome: ').strip()
email = input('E-mail (@grupoaltamed.com.br): ').strip().lower()
senha = getpass('Senha (mínimo 8 caracteres, com letras e números): ')
confirmacao = getpass('Repita a senha: ')

# Usa as mesmas regras do formulário do painel
verificacoes = (validar_nome(nome), validar_email(email), validar_senha(senha, confirmacao))
erros = [erro for erro in verificacoes if erro]
gerencia = execute_one("SELECT id_perfil FROM perfis WHERE nome = 'Gerência'")
if gerencia is None:
    erros.append('O perfil Gerência não existe. Importe o banco.sql antes.')

if erros:
    for erro in erros:
        print('-', erro)
    print('Nada foi gravado. Rode de novo.')
else:
    try:
        novo_id = execute_insert(
            'INSERT INTO usuarios (nome, email, senha, perfil_id) VALUES (%s, %s, %s, %s)',
            (nome, email, generate_password_hash(senha), gerencia['id_perfil']),
        )
        print(f'Usuário criado (código {novo_id}). Já pode entrar no painel.')
    except Error as erro:
        if erro.errno == 1062:
            print('Já existe um usuário com esse e-mail.')
        else:
            raise
