from db import execute_one

# Validação do cadastro e da edição de usuários do painel.
# id_usuario = 0 no cadastro; na edição, é o código do usuário que está sendo alterado
# (assim a busca de e-mail repetido não acusa o próprio usuário).

PERFIS_USUARIO = ['Responsável', 'Gerência']
DOMINIO = '@grupoaltamed.com.br'


def validar_usuario(nome, email, perfil, senha, id_usuario=0):
    erros = []

    if not nome:
        erros.append('Informe o nome do usuário.')
    elif len(nome) < 3:
        erros.append('O nome precisa ter pelo menos 3 caracteres.')
    elif len(nome) > 120:
        erros.append('O nome pode ter no máximo 120 caracteres.')

    if not email:
        erros.append('Informe o e-mail.')
    elif len(email) > 120:
        erros.append('O e-mail pode ter no máximo 120 caracteres.')
    elif not email.endswith(DOMINIO) or email == DOMINIO:
        erros.append(f'Use um e-mail {DOMINIO}.')

    if perfil not in PERFIS_USUARIO:
        erros.append('Escolha um perfil válido.')

    # No cadastro a senha é obrigatória. Na edição, senha vazia mantém a atual.
    if id_usuario == 0 and not senha:
        erros.append('Informe a senha inicial.')
    elif senha and len(senha) < 8:
        erros.append('A senha precisa ter pelo menos 8 caracteres.')
    elif senha and len(senha) > 72:
        erros.append('A senha pode ter no máximo 72 caracteres.')

    if not erros:
        repetido = execute_one(
            'SELECT id_usuario FROM usuarios WHERE email = %s AND id_usuario <> %s',
            (email, id_usuario),
        )
        if repetido:
            erros.append('Já existe um usuário com este e-mail.')

    return erros
