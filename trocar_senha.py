from getpass import getpass

from werkzeug.security import generate_password_hash

from db import execute_one, execute_query
from validacoes.validacoes_usuario import validar_senha

# Troca a senha de um usuário do painel (por exemplo, quando alguém esquece a senha).
# Rode com o venv ativo:
#   python trocar_senha.py
# A senha não aparece enquanto você digita.

print('Troca de senha')
email = input('E-mail do usuário: ').strip().lower()

usuario = execute_one('SELECT id_usuario, nome FROM usuarios WHERE email = %s', (email,))
if usuario is None:
    print('Não existe usuário com esse e-mail.')
else:
    senha = getpass('Nova senha (mínimo 8 caracteres, com letras e números): ')
    confirmacao = getpass('Repita a nova senha: ')

    # Mesmas regras do formulário do painel (validacoes/validacoes_usuario.py)
    erro = validar_senha(senha, confirmacao)
    if erro:
        print(erro, 'Nada foi alterado.')
    else:
        execute_query(
            'UPDATE usuarios SET senha = %s WHERE id_usuario = %s',
            (generate_password_hash(senha), usuario['id_usuario']),
        )
        print(f'Senha de {usuario["nome"]} alterada. Já pode entrar no painel com a senha nova.')
