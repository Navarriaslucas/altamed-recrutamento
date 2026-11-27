from db import execute_one

# =============================================================================
# VALIDAÇÃO DO PERFIL (Capítulos 12 e 13)
# =============================================================================
# Devolve a lista de erros (vazia se estiver tudo certo).
# id_perfil = 0 no cadastro; na edição, é o código do perfil que está sendo alterado.


def validar_perfil(nome, descricao, id_perfil=0):
    erros = []

    if not nome:
        erros.append('Informe o nome do perfil.')
    elif len(nome) < 3:
        erros.append('O nome do perfil deve ter pelo menos 3 caracteres.')
    elif len(nome) > 100:
        erros.append('O nome do perfil deve ter no máximo 100 caracteres.')

    # descricao é opcional: só confere o tamanho quando veio preenchida
    if descricao and len(descricao) > 255:
        erros.append('A descrição deve ter no máximo 255 caracteres.')

    # Só consulta o banco se o nome já passou nas regras acima.
    # A collation utf8mb4_unicode_ci ignora maiúsculas e acentos: 'gerencia' = 'Gerência'.
    if not erros:
        repetido = execute_one(
            'SELECT id_perfil FROM perfis WHERE nome = %s AND id_perfil <> %s',
            (nome, id_perfil),
        )
        if repetido:
            erros.append('Já existe um perfil com este nome.')

    return erros
