from getpass import getpass

from mysql.connector import Error
from werkzeug.security import generate_password_hash

from db import execute_insert

# Cria o primeiro usuário da Gerência. Rode uma vez, depois de importar o banco.sql:
#   python criar_admin.py
# Os demais usuários são cadastrados pelo próprio painel.

print('Cadastro do usuário da Gerência')
nome = input('Nome: ').strip()
email = input('E-mail (@grupoaltamed.com.br): ').strip().lower()
senha = getpass('Senha (mínimo 8 caracteres): ')

if not nome or not email.endswith('@grupoaltamed.com.br') or len(senha) < 8:
    print('Dados inválidos. Confira o nome, o e-mail e a senha e rode de novo.')
else:
    try:
        novo_id = execute_insert(
            'INSERT INTO usuarios (nome, email, senha, perfil) VALUES (%s, %s, %s, %s)',
            (nome, email, generate_password_hash(senha), 'Gerência'),
        )
        print(f'Usuário criado (código {novo_id}). Já pode entrar no painel.')
    except Error as erro:
        if erro.errno == 1062:
            print('Já existe um usuário com esse e-mail.')
        else:
            raise
