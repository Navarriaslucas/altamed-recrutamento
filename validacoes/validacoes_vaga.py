# Validação dos dados da vaga. Devolve uma lista de erros (vazia se estiver tudo certo).
# Os limites batem com o maxlength do formulário e com o tamanho das colunas no banco.

LIMITE_TEXTO_LONGO = 5000


def validar_vaga(vaga):
    erros = []

    titulo = vaga['titulo']
    if not titulo:
        erros.append('Informe o título da vaga.')
    elif len(titulo) < 3:
        erros.append('O título da vaga precisa ter pelo menos 3 caracteres.')
    elif len(titulo) > 120:
        erros.append('O título da vaga pode ter no máximo 120 caracteres.')

    if vaga['area'] and len(vaga['area']) > 80:
        erros.append('A área pode ter no máximo 80 caracteres.')

    if vaga['modalidade'] and len(vaga['modalidade']) > 80:
        erros.append('O local / modalidade pode ter no máximo 80 caracteres.')

    if vaga['piso'] and len(vaga['piso']) > 60:
        erros.append('O piso salarial pode ter no máximo 60 caracteres.')

    textos_longos = (
        ('descricao', 'A descrição'),
        ('requisitos', 'Os requisitos'),
        ('atividades', 'As atividades'),
    )
    for campo, nome in textos_longos:
        if vaga[campo] and len(vaga[campo]) > LIMITE_TEXTO_LONGO:
            erros.append(f'{nome} pode ter no máximo {LIMITE_TEXTO_LONGO} caracteres.')

    return erros
