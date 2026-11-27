import re
from datetime import datetime

# Validação da candidatura enviada pelo site e da ficha de entrevista do painel.

ETAPAS = ['Novo', 'Triagem', 'Entrevista', 'Teste', 'Aprovado', 'Reprovado']
LIMITE_RESPOSTA = 2000


def validar_dados_pessoais(nome, telefone, email):
    erros = []

    if not nome:
        erros.append('Informe seu nome completo.')
    elif len(nome) < 3:
        erros.append('O nome precisa ter pelo menos 3 caracteres.')
    elif len(nome) > 120:
        erros.append('O nome pode ter no máximo 120 caracteres.')

    # Aceita o telefone com ou sem máscara: conta só os números (DDD + número)
    numeros = re.sub(r'\D', '', telefone)
    if not telefone:
        erros.append('Informe seu telefone.')
    elif len(numeros) not in (10, 11) or len(telefone) > 30:
        erros.append('Informe o telefone com DDD, por exemplo (14) 99999-0000.')

    if not email:
        erros.append('Informe seu e-mail.')
    elif len(email) > 120:
        erros.append('O e-mail pode ter no máximo 120 caracteres.')
    elif not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        erros.append('Informe um e-mail válido.')

    return erros


def validar_questionario(form, perguntas):
    """Confere se todas as perguntas foram respondidas.
    Nas de múltipla escolha, a resposta precisa ser uma das opções da lista
    (a pessoa pode alterar o HTML pelo F12 e mandar outra coisa)."""
    erros = []
    for numero, pergunta in enumerate(perguntas, start=1):
        resposta = form.get(pergunta['id'], '').strip()
        if not resposta:
            erros.append(f'Responda a pergunta {numero} do questionário.')
        elif pergunta['tipo'] == 'mc' and resposta not in pergunta['opcoes']:
            erros.append(f'Escolha uma das opções da pergunta {numero}.')
        elif len(resposta) > LIMITE_RESPOSTA:
            erros.append(f'A resposta da pergunta {numero} pode ter no máximo '
                         f'{LIMITE_RESPOSTA} caracteres.')
    return erros


def validar_disc(form, perguntas_disc):
    """Em cada pergunta o candidato marca a opção que MAIS combina e a que MENOS combina com ele
    (campos disc_<pergunta>_mais e disc_<pergunta>_menos, com a letra da opção).
    Pontuação de cada pergunta: a opção "mais" vale 2, a "menos" vale 0 e as outras duas valem 1.
    Devolve (respostas, totais, erros)."""
    respostas = {}
    totais = {'D': 0, 'I': 0, 'S': 0, 'C': 0}
    erros = []

    # numero é a posição na tela (1, 2, 3...), que é o que o candidato enxerga
    for numero, pergunta in enumerate(perguntas_disc, start=1):
        letras = [opcao['letra'] for opcao in pergunta['opcoes']]
        mais = form.get(f"disc_{pergunta['n']}_mais", '')
        menos = form.get(f"disc_{pergunta['n']}_menos", '')

        if mais not in letras or menos not in letras:
            erros.append(f'Teste de perfil, pergunta {numero}: marque a opção que mais '
                         'combina e a que menos combina com você.')
        elif mais == menos:
            erros.append(f'Teste de perfil, pergunta {numero}: a mesma opção não pode '
                         'ser "mais" e "menos" ao mesmo tempo.')
        else:
            respostas[str(pergunta['n'])] = {'mais': mais, 'menos': menos}
            for opcao in pergunta['opcoes']:
                if opcao['letra'] == mais:
                    pontos = 2
                elif opcao['letra'] == menos:
                    pontos = 0
                else:
                    pontos = 1
                totais[opcao['perfil']] += pontos

    return respostas, totais, erros


def validar_entrevista(etapa, data_entrevista, parecer):
    erros = []

    if etapa not in ETAPAS:
        erros.append('Escolha uma etapa válida.')

    if data_entrevista:
        try:
            datetime.strptime(data_entrevista, '%Y-%m-%d')
        except ValueError:
            erros.append('Informe uma data de entrevista válida.')

    if parecer and len(parecer) > 5000:
        erros.append('O parecer pode ter no máximo 5000 caracteres.')

    return erros
