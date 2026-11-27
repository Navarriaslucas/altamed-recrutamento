# =============================================================================
# Recrutamento — Grupo Altamed (Flask + MySQL)
# =============================================================================
# Organização deste arquivo, de cima para baixo:
#   1. Configuração do Flask (.env, SECRET_KEY, CSRF)
#   2. Dados fixos (perguntas do questionário e do DISC, unidades)
#   3. Funções de apoio
#   4. Login e permissão
#   5. Páginas de erro (403, 404, 500)
#   6. Rotas: site público, login, dashboard, vagas, candidatos, usuários e perfis
#
# Outros arquivos:
#   db.py          -> conexão com o MySQL (execute_query, execute_one, execute_insert)
#   validacoes/    -> uma validação por tabela (vaga, candidato, usuário, perfil)
#   templates/     -> páginas HTML (Jinja), com os layouts em templates/layout
#   static/        -> style.css, app.js e logo
#   banco.sql      -> criação do banco e das tabelas
# =============================================================================

import json
import math
import os
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from flask_wtf.csrf import CSRFError, CSRFProtect
from mysql.connector import Error
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute_insert, execute_one, execute_query
from validacoes.validacoes_candidato import (ETAPAS, validar_dados_pessoais, validar_disc,
                                             validar_entrevista, validar_questionario)
from validacoes.validacoes_perfil import validar_perfil
from validacoes.validacoes_usuario import (UFS, formatar_celular, formatar_cep, formatar_cpf,
                                           validar_usuario)
from validacoes.validacoes_vaga import validar_vaga


# =============================================================================
# 1. CONFIGURAÇÃO DO FLASK
# =============================================================================

# Lê o .env (SECRET_KEY e dados do banco) para as variáveis de ambiente
load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv('SECRET_KEY')
if not app.secret_key:
    raise RuntimeError('Defina a SECRET_KEY no arquivo .env (veja o .env.example).')

# O cookie da sessão não pode ser lido pelo JavaScript e não vai em links de outros sites
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# A candidatura com o DISC é longa: o token do formulário vale 3 horas em vez de 1
app.config['WTF_CSRF_TIME_LIMIT'] = 3 * 60 * 60

# Liga a proteção CSRF: todo formulário POST precisa do campo csrf_token
csrf = CSRFProtect(app)


# =============================================================================
# 2. DADOS FIXOS
# =============================================================================

# Perguntas e perfis do teste DISC (extraídos da planilha)
caminho_disc = os.path.join(os.path.dirname(__file__), 'data', 'disc.json')
with open(caminho_disc, encoding='utf-8') as arquivo:
    DISC = json.load(arquivo)

# A planilha tem 26 perguntas. O formulário usa as 12 mais ligadas ao trabalho e com
# respostas curtas, para a candidatura ficar rápida. Todas têm uma opção de cada perfil.
PERGUNTAS_DISC_USADAS = [4, 5, 6, 10, 12, 14, 15, 17, 20, 21, 22, 24]
PERGUNTAS_DISC = [p for p in DISC['perguntas'] if p['n'] in PERGUNTAS_DISC_USADAS]

PERFIS_DISC = {'D': 'Dominante', 'I': 'Influente', 'S': 'Estável', 'C': 'Condescendente'}
STATUS_VAGA = ['aberta', 'pausada', 'encerrada']

# Lista de candidatos: quantos por página e as ordenações permitidas
# (ORDER BY não aceita %s, por isso só entra no SQL o texto desta lista)
POR_PAGINA = 10
ORDENACOES = {
    'recentes': 'c.criado_em DESC, c.id_candidato DESC',
    'nome': 'c.nome ASC, c.id_candidato ASC',
}

# Unidades mostradas no site público (página inicial e rodapé)
UNIDADES = [
    ('Campinas', '(19) 2515-4878'),
    ('São Paulo', '(11) 3082-2222'),
    ('Valinhos', '(19) 3517-9797'),
    ('Barra Bonita', '(14) 98807-4628'),
]

# Questionário de cultura: 'mc' = múltipla escolha, 'texto' = resposta livre.
# Ficaram as 3 situações práticas (segurança, norma e cliente) e uma pergunta aberta.
# Os códigos q1, q3, q5 e q6 continuam os mesmos para as respostas antigas aparecerem.
PERGUNTAS = [
    {
        'id': 'q1',
        'tipo': 'mc',
        'texto': 'Um colega comete um erro que pode afetar a segurança de um paciente. '
                 'O que você faz?',
        'opcoes': [
            'Aviso o colega e a liderança imediatamente',
            'Espero ver se alguém percebe',
            'Corrijo sozinho sem avisar ninguém',
            'Não é minha responsabilidade',
        ],
    },
    {
        'id': 'q3',
        'tipo': 'mc',
        'texto': 'Diante de uma norma de segurança que você considera burocrática:',
        'opcoes': [
            'Sigo e proponho melhorias pelos canais certos',
            'Sigo só quando estou sendo observado',
            'Ignoro se atrapalhar a produtividade',
            'Sigo sem questionar nada',
        ],
    },
    {
        'id': 'q5',
        'tipo': 'mc',
        'texto': 'Um cliente está insatisfeito com o atendimento. Você:',
        'opcoes': [
            'Escuto, resolvo ou encaminho com retorno ao cliente',
            'Explico que seguimos o procedimento',
            'Passo para outra pessoa',
            'Evito o contato',
        ],
    },
    {
        'id': 'q6',
        'tipo': 'texto',
        'texto': 'Em poucas linhas: por que você quer trabalhar com saúde ocupacional '
                 'no Grupo Altamed?',
    },
]


# =============================================================================
# 3. FUNÇÕES DE APOIO
# =============================================================================

def preparar_candidato(candidato):
    """Acrescenta ao dicionário que veio do banco os dados calculados do DISC
    (totais e fator dominante) e a lista de respostas do questionário."""
    if candidato['disc_d'] is None:
        candidato['disc_totais'] = None
        candidato['disc_dominante'] = None
    else:
        totais = {
            'D': candidato['disc_d'],
            'I': candidato['disc_i'],
            'S': candidato['disc_s'],
            'C': candidato['disc_c'],
        }
        candidato['disc_totais'] = totais
        candidato['disc_dominante'] = max(totais, key=totais.get)

    respostas = json.loads(candidato.get('respostas') or '{}')
    candidato['lista_respostas'] = [
        (pergunta['texto'], respostas.get(pergunta['id'], '—')) for pergunta in PERGUNTAS
    ]
    return candidato


def texto_ou_none(campo):
    """Lê um campo do formulário. Campo opcional vazio vira None (NULL no banco)."""
    return request.form.get(campo, '').strip() or None


def mostrar_erros(erros):
    """Cada erro de validação vira um aviso vermelho (categoria 'danger')."""
    for erro in erros:
        flash(erro, 'danger')


@app.template_filter('iniciais')
def iniciais(nome):
    """Filtro do Jinja: 'Lucas Navarrias' vira 'LN' (círculo do menu e do Kanban)."""
    partes = (nome or '').split()
    if not partes:
        return '?'
    if len(partes) == 1:
        return partes[0][0].upper()
    return (partes[0][0] + partes[-1][0]).upper()


# =============================================================================
# 4. LOGIN E PERMISSÃO
# =============================================================================

def usuario_logado():
    """Devolve o usuário da sessão (ou None). Consulta o banco só uma vez por requisição
    e guarda o resultado em g (variável que vale até o fim da requisição)."""
    if 'usuario' not in g:
        g.usuario = None
        id_usuario = session.get('id_usuario')
        if id_usuario:
            # JOIN com perfis: o nome do perfil decide as permissões (Gerência ou não)
            g.usuario = execute_one(
                'SELECT u.id_usuario, u.nome, u.email, u.ativo, p.nome AS perfil '
                'FROM usuarios u '
                'JOIN perfis p ON p.id_perfil = u.perfil_id '
                'WHERE u.id_usuario = %s',
                (id_usuario,),
            )
    return g.usuario


def login_required(funcao):
    """Decorador: só deixa entrar na rota quem está logado e com o usuário ativo."""
    @wraps(funcao)
    def verificar(*args, **kwargs):
        usuario = usuario_logado()
        if not usuario or not usuario['ativo']:
            flash('Entre com seu e-mail e senha para acessar o painel.', 'warning')
            return redirect(url_for('login'))
        return funcao(*args, **kwargs)
    return verificar


def gerencia_required(funcao):
    """Decorador: além de logado, o usuário precisa ter o perfil Gerência (senão, 403)."""
    @wraps(funcao)
    @login_required
    def verificar(*args, **kwargs):
        if usuario_logado()['perfil'] != 'Gerência':
            abort(403)
        return funcao(*args, **kwargs)
    return verificar


@app.context_processor
def variaveis_dos_templates():
    """Variáveis que todos os templates enxergam sem precisar passar no render_template."""
    # Se o banco cair, as páginas de erro ainda precisam abrir
    try:
        usuario = usuario_logado()
    except Error:
        usuario = None

    return {
        'me': usuario,
        'ETAPAS': ETAPAS,
        'UNIDADES': UNIDADES,
        'ano': datetime.now().year,
    }


def eh_gerencia():
    """True se o usuário logado tem o perfil Gerência."""
    return usuario_logado()['perfil'] == 'Gerência'


def pode_ver_vaga(dono_da_vaga):
    """A Gerência acessa todas as vagas; o responsável, só as dele."""
    return eh_gerencia() or dono_da_vaga == usuario_logado()['id_usuario']


def filtro_vagas_visiveis():
    """Trecho de WHERE (e parâmetros) para as listas do painel.
    A tabela de vagas sempre usa o apelido v nas consultas que chamam esta função."""
    if eh_gerencia():
        return ' WHERE 1=1', []
    return ' WHERE v.usuario_id = %s', [usuario_logado()['id_usuario']]


def buscar_minha_vaga(id_vaga):
    """Busca a vaga e confere a permissão (404 se não existe, 403 se é de outro)."""
    vaga = execute_one(
        'SELECT id_vaga, titulo, area, modalidade, descricao, requisitos, atividades, '
        'piso, status, usuario_id '
        'FROM vagas '
        'WHERE id_vaga = %s',
        (id_vaga,),
    )
    if vaga is None:
        abort(404)
    if not pode_ver_vaga(vaga['usuario_id']):
        abort(403)
    return vaga


def buscar_meu_candidato(id_candidato, na_lixeira=False):
    """Busca o candidato junto com o título da vaga e confere a permissão.
    na_lixeira=False procura só os ativos; True procura só os que estão na lixeira."""
    if na_lixeira:
        condicao_lixeira = ' AND c.deletado_em IS NOT NULL'
    else:
        condicao_lixeira = ' AND c.deletado_em IS NULL'

    candidato = execute_one(
        'SELECT c.*, v.titulo AS vaga_titulo, v.usuario_id '
        'FROM candidatos c '
        'JOIN vagas v ON v.id_vaga = c.vaga_id '
        'WHERE c.id_candidato = %s' + condicao_lixeira,
        (id_candidato,),
    )
    if candidato is None:
        abort(404)
    if not pode_ver_vaga(candidato['usuario_id']):
        abort(403)
    return preparar_candidato(candidato)


# =============================================================================
# 5. PÁGINAS DE ERRO
# =============================================================================
# O ", 403" (ou 404, 500) no return é obrigatório: sem ele a resposta sai com 200.

@app.errorhandler(403)
def acesso_negado(erro):
    """Página mostrada quando alguém tenta abrir o que não pode."""
    return render_template('403.html'), 403


@app.errorhandler(404)
def pagina_nao_encontrada(erro):
    """Endereço que não existe ou registro que não foi encontrado."""
    return render_template('404.html'), 404


@app.errorhandler(500)
def erro_no_servidor(erro):
    """Erro inesperado no código ou no banco (com debug ligado, aparece o depurador)."""
    return render_template('500.html'), 500


@app.errorhandler(CSRFError)
def formulario_expirado(erro):
    """O token do formulário venceu ou não veio: volta para a página anterior com aviso."""
    flash('O formulário expirou ou veio incompleto. Confira os dados e envie de novo.', 'danger')
    return redirect(request.referrer or url_for('index'))


# =============================================================================
# 6. ROTAS — SITE PÚBLICO
# =============================================================================

@app.route('/')
def index():
    """Página inicial com o mural das vagas abertas."""
    vagas = execute_query(
        "SELECT id_vaga, titulo, area, modalidade, descricao, piso "
        "FROM vagas "
        "WHERE status = 'aberta' "
        "ORDER BY criado_em DESC, id_vaga DESC",
        fetch=True,
    )
    return render_template('index.html', vagas=vagas)


@app.route('/vagas/<int:id_vaga>')
def vaga(id_vaga):
    """Página de uma vaga. Vaga pausada ou encerrada não aparece (404)."""
    vaga_encontrada = execute_one(
        "SELECT id_vaga, titulo, area, modalidade, descricao, requisitos, atividades, piso "
        "FROM vagas "
        "WHERE id_vaga = %s AND status = 'aberta'",
        (id_vaga,),
    )
    if vaga_encontrada is None:
        abort(404)
    return render_template('vaga.html', vaga=vaga_encontrada)


@app.route('/vagas/<int:id_vaga>/candidatar', methods=['GET', 'POST'])
def candidatar(id_vaga):
    """Formulário de candidatura: dados pessoais, questionário de cultura, DISC e LGPD.
    Com erro, volta o formulário preenchido; sem erro, grava e vai para o agradecimento."""
    vaga_encontrada = execute_one(
        "SELECT id_vaga, titulo FROM vagas WHERE id_vaga = %s AND status = 'aberta'",
        (id_vaga,),
    )
    if vaga_encontrada is None:
        abort(404)

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        telefone = request.form.get('telefone', '').strip()
        email = request.form.get('email', '').strip().lower()

        # Junta os erros de todas as partes para mostrar tudo de uma vez
        erros = validar_dados_pessoais(nome, telefone, email)
        erros += validar_questionario(request.form, PERGUNTAS)
        respostas_disc, totais, erros_disc = validar_disc(request.form, PERGUNTAS_DISC)
        erros += erros_disc
        if not request.form.get('lgpd'):
            erros.append('É necessário aceitar a política de privacidade para enviar.')

        if erros:
            mostrar_erros(erros)
        else:
            respostas = {pergunta['id']: request.form[pergunta['id']].strip()
                         for pergunta in PERGUNTAS}
            try:
                execute_insert(
                    'INSERT INTO candidatos (vaga_id, nome, telefone, email, respostas, '
                    'disc_respostas, disc_d, disc_i, disc_s, disc_c) '
                    'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
                    (
                        id_vaga, nome, telefone, email,
                        json.dumps(respostas, ensure_ascii=False),
                        json.dumps(respostas_disc),
                        totais['D'], totais['I'], totais['S'], totais['C'],
                    ),
                )
                return redirect(url_for('obrigado'))
            except Error as erro:
                # 1062 = o UNIQUE (vaga_id, email) do banco barrou a segunda candidatura
                if erro.errno == 1062:
                    flash('Já recebemos uma candidatura com este e-mail para esta vaga.',
                          'danger')
                else:
                    raise

    return render_template('candidatura.html', vaga=vaga_encontrada, perguntas=PERGUNTAS,
                           disc=PERGUNTAS_DISC, form=request.form)


@app.route('/obrigado')
def obrigado():
    """Página de agradecimento depois de enviar a candidatura."""
    return render_template('obrigado.html')


@app.route('/privacidade')
def privacidade():
    """Política de privacidade (LGPD)."""
    return render_template('privacidade.html')


# =============================================================================
# 6. ROTAS — LOGIN
# =============================================================================

@app.route('/admin/login', methods=['GET', 'POST'])
def login():
    """Tela de login do painel. Confere o e-mail e o hash da senha."""
    email = ''
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        senha = request.form.get('senha', '')
        usuario = execute_one(
            'SELECT id_usuario, senha, ativo FROM usuarios WHERE email = %s',
            (email,),
        )
        if usuario and usuario['ativo'] and check_password_hash(usuario['senha'], senha):
            session.clear()
            session['id_usuario'] = usuario['id_usuario']
            return redirect(url_for('dashboard'))

        # Mesma mensagem para e-mail ou senha errados: não entrega qual dos dois existe
        flash('E-mail ou senha incorretos.', 'danger')
    return render_template('login.html', email=email)


@app.route('/admin/sair', methods=['POST'])
def logout():
    """Sai do painel (apaga a sessão). É POST para não sair sem querer por um link."""
    session.clear()
    return redirect(url_for('index'))


# =============================================================================
# 6. ROTAS — PAINEL: DASHBOARD
# =============================================================================

@app.route('/admin')
@login_required
def dashboard():
    """Números gerais e gráficos. Candidatos na lixeira não entram nas contas."""
    filtro, params = filtro_vagas_visiveis()

    vagas = execute_query(
        'SELECT v.id_vaga, v.titulo, v.status, COUNT(c.id_candidato) AS total_candidatos '
        'FROM vagas v '
        'LEFT JOIN candidatos c ON c.vaga_id = v.id_vaga AND c.deletado_em IS NULL'
        + filtro +
        ' GROUP BY v.id_vaga, v.titulo, v.status, v.criado_em'
        ' ORDER BY v.criado_em DESC',
        params,
        fetch=True,
    )

    linhas_etapa = execute_query(
        'SELECT c.etapa, COUNT(*) AS total '
        'FROM candidatos c '
        'JOIN vagas v ON v.id_vaga = c.vaga_id'
        + filtro +
        ' AND c.deletado_em IS NULL'
        ' GROUP BY c.etapa',
        params,
        fetch=True,
    )

    # Começa todas as etapas com zero, para as que não têm ninguém aparecerem no gráfico
    por_etapa = {etapa: 0 for etapa in ETAPAS}
    for linha in linhas_etapa:
        por_etapa[linha['etapa']] = linha['total']

    total = sum(por_etapa.values())
    if total:
        conversao = round(100 * por_etapa['Aprovado'] / total, 1)
    else:
        conversao = 0
    abertas = sum(1 for vaga_item in vagas if vaga_item['status'] == 'aberta')

    return render_template('dashboard.html', abertas=abertas, total=total,
                           conversao=conversao, por_etapa=por_etapa, vagas=vagas)


# =============================================================================
# 6. ROTAS — PAINEL: VAGAS
# =============================================================================

@app.route('/admin/vagas')
@login_required
def listar_vagas():
    """Lista de vagas com o responsável e a quantidade de candidatos ativos."""
    filtro, params = filtro_vagas_visiveis()
    vagas = execute_query(
        'SELECT v.id_vaga, v.titulo, v.area, v.modalidade, v.status, '
        'u.nome AS responsavel, COUNT(c.id_candidato) AS total_candidatos '
        'FROM vagas v '
        'JOIN usuarios u ON u.id_usuario = v.usuario_id '
        'LEFT JOIN candidatos c ON c.vaga_id = v.id_vaga AND c.deletado_em IS NULL'
        + filtro +
        ' GROUP BY v.id_vaga, v.titulo, v.area, v.modalidade, v.status, u.nome, v.criado_em'
        ' ORDER BY v.criado_em DESC',
        params,
        fetch=True,
    )
    return render_template('vagas/vagas_lista.html', vagas=vagas)


def ler_formulario_vaga():
    """Junta os campos do formulário de vaga num dicionário (vazio vira None)."""
    campos = ('titulo', 'area', 'modalidade', 'piso', 'descricao', 'requisitos', 'atividades')
    return {campo: texto_ou_none(campo) for campo in campos}


@app.route('/admin/vagas/inserir', methods=['GET', 'POST'])
@login_required
def inserir_vaga():
    """Cadastro de vaga. A vaga fica no nome de quem cadastrou."""
    vaga_nova = {
        'titulo': '', 'area': '', 'modalidade': '', 'piso': '',
        'descricao': '', 'requisitos': '', 'atividades': '',
    }

    if request.method == 'POST':
        vaga_nova = ler_formulario_vaga()
        erros = validar_vaga(vaga_nova)
        if erros:
            mostrar_erros(erros)
        else:
            novo_id = execute_insert(
                'INSERT INTO vagas (titulo, area, modalidade, piso, descricao, requisitos, '
                'atividades, usuario_id) '
                'VALUES (%s, %s, %s, %s, %s, %s, %s, %s)',
                (
                    vaga_nova['titulo'], vaga_nova['area'], vaga_nova['modalidade'],
                    vaga_nova['piso'], vaga_nova['descricao'], vaga_nova['requisitos'],
                    vaga_nova['atividades'], usuario_logado()['id_usuario'],
                ),
            )
            flash(f'Vaga "{vaga_nova["titulo"]}" cadastrada (código {novo_id}).', 'success')
            return redirect(url_for('listar_vagas'))

    return render_template('vagas/vaga_form.html', vaga=vaga_nova, acao='criar', id_vaga=None)


@app.route('/admin/vagas/<int:id_vaga>/editar', methods=['GET', 'POST'])
@login_required
def editar_vaga(id_vaga):
    """Edição de vaga. O código vem da URL e a permissão é conferida antes."""
    vaga_atual = buscar_minha_vaga(id_vaga)

    if request.method == 'POST':
        vaga_atual = ler_formulario_vaga()
        erros = validar_vaga(vaga_atual)
        if erros:
            mostrar_erros(erros)
        else:
            execute_query(
                'UPDATE vagas '
                'SET titulo = %s, area = %s, modalidade = %s, piso = %s, '
                'descricao = %s, requisitos = %s, atividades = %s '
                'WHERE id_vaga = %s',
                (
                    vaga_atual['titulo'], vaga_atual['area'], vaga_atual['modalidade'],
                    vaga_atual['piso'], vaga_atual['descricao'], vaga_atual['requisitos'],
                    vaga_atual['atividades'], id_vaga,
                ),
            )
            flash(f'Vaga "{vaga_atual["titulo"]}" atualizada.', 'success')
            return redirect(url_for('listar_vagas'))

    return render_template('vagas/vaga_form.html', vaga=vaga_atual, acao='editar',
                           id_vaga=id_vaga)


@app.route('/admin/vagas/<int:id_vaga>/status', methods=['POST'])
@login_required
def mudar_status_vaga(id_vaga):
    """Reabre, pausa ou encerra a vaga. Só vaga aberta aparece no site."""
    buscar_minha_vaga(id_vaga)
    novo_status = request.form.get('status')
    mensagens = {
        'aberta': 'Vaga reaberta.',
        'pausada': 'Vaga pausada.',
        'encerrada': 'Vaga encerrada.',
    }

    if novo_status in STATUS_VAGA:
        execute_query('UPDATE vagas SET status = %s WHERE id_vaga = %s', (novo_status, id_vaga))
        flash(mensagens[novo_status], 'success')
    else:
        flash('Status inválido.', 'danger')
    return redirect(url_for('listar_vagas'))


@app.route('/admin/vagas/<int:id_vaga>/excluir', methods=['POST'])
@login_required
def excluir_vaga(id_vaga):
    """Exclui a vaga, desde que ela não tenha nenhum candidato (nem na lixeira)."""
    vaga_atual = buscar_minha_vaga(id_vaga)

    # Vaga com candidatos não pode sumir: o histórico depende dela. O caminho é encerrar.
    linha = execute_one('SELECT COUNT(*) AS total FROM candidatos WHERE vaga_id = %s',
                        (id_vaga,))
    if linha['total'] > 0:
        flash(f'A vaga "{vaga_atual["titulo"]}" tem candidatos e não pode ser excluída. '
              'Use "Encerrar".', 'danger')
        return redirect(url_for('listar_vagas'))

    try:
        execute_query('DELETE FROM vagas WHERE id_vaga = %s', (id_vaga,))
        flash(f'Vaga "{vaga_atual["titulo"]}" excluída.', 'success')
    except Error as erro:
        # 1451 = a chave estrangeira barrou (chegou um candidato entre a contagem e o DELETE)
        if erro.errno == 1451:
            flash('A vaga recebeu candidatos e não pode mais ser excluída. Use "Encerrar".',
                  'danger')
        else:
            raise
    return redirect(url_for('listar_vagas'))


@app.route('/admin/vagas/<int:id_vaga>/kanban')
@login_required
def kanban(id_vaga):
    """Kanban da vaga: os candidatos ativos separados em uma coluna por etapa."""
    vaga_atual = buscar_minha_vaga(id_vaga)
    candidatos = execute_query(
        'SELECT id_candidato, nome, email, etapa, entrevistado, '
        'disc_d, disc_i, disc_s, disc_c '
        'FROM candidatos '
        'WHERE vaga_id = %s AND deletado_em IS NULL '
        'ORDER BY criado_em, id_candidato',
        (id_vaga,),
        fetch=True,
    )

    colunas = {etapa: [] for etapa in ETAPAS}
    for candidato in candidatos:
        colunas[candidato['etapa']].append(preparar_candidato(candidato))

    return render_template('vagas/kanban.html', vaga=vaga_atual, colunas=colunas)


# =============================================================================
# 6. ROTAS — PAINEL: CANDIDATOS
# =============================================================================

@app.route('/admin/candidatos')
@login_required
def listar_candidatos():
    """Lista de candidatos com busca, filtros, ordenação e paginação (Capítulo 12.1)."""
    busca = request.args.get('busca', '').strip()
    etapa = request.args.get('etapa', '')
    id_vaga = request.args.get('vaga', 0, type=int)
    ordem = request.args.get('ordem', 'recentes')
    pagina = request.args.get('pagina', 1, type=int)

    # Valores fora da lista voltam para o padrão
    if etapa not in ETAPAS:
        etapa = ''
    if ordem not in ORDENACOES:
        ordem = 'recentes'

    # Vagas que o usuário pode ver (para o filtro e para conferir o código recebido)
    filtro, params = filtro_vagas_visiveis()
    vagas = execute_query(
        'SELECT v.id_vaga, v.titulo FROM vagas v' + filtro + ' ORDER BY v.titulo',
        params,
        fetch=True,
    )
    if id_vaga not in [vaga_item['id_vaga'] for vaga_item in vagas]:
        id_vaga = 0

    # Monta o WHERE aos poucos. Só entram no SQL trechos fixos; os valores vão em params.
    condicoes = filtro + ' AND c.deletado_em IS NULL'
    if busca:
        condicoes += ' AND (c.nome LIKE %s OR c.email LIKE %s)'
        params = params + ['%' + busca + '%', '%' + busca + '%']
    if etapa:
        condicoes += ' AND c.etapa = %s'
        params = params + [etapa]
    if id_vaga:
        condicoes += ' AND c.vaga_id = %s'
        params = params + [id_vaga]

    # A contagem usa as mesmas condições da lista
    base = ' FROM candidatos c JOIN vagas v ON v.id_vaga = c.vaga_id'
    total = execute_one('SELECT COUNT(*) AS total' + base + condicoes, params)['total']

    # Página fora do intervalo (0, 99, abc...) volta para dentro dele
    total_paginas = max(1, math.ceil(total / POR_PAGINA))
    pagina = min(max(pagina, 1), total_paginas)
    deslocamento = (pagina - 1) * POR_PAGINA

    candidatos = execute_query(
        'SELECT c.id_candidato, c.nome, c.email, c.etapa, c.criado_em, '
        'v.titulo AS vaga_titulo, c.disc_d, c.disc_i, c.disc_s, c.disc_c'
        + base + condicoes +
        ' ORDER BY ' + ORDENACOES[ordem] +
        ' LIMIT %s OFFSET %s',
        params + [POR_PAGINA, deslocamento],
        fetch=True,
    )
    for candidato in candidatos:
        preparar_candidato(candidato)

    return render_template('candidatos/candidatos_lista.html', candidatos=candidatos,
                           vagas=vagas, busca=busca, etapa=etapa, id_vaga=id_vaga,
                           ordem=ordem, pagina=pagina, total=total,
                           total_paginas=total_paginas)


@app.route('/admin/candidatos/<int:id_candidato>/etapa', methods=['POST'])
@login_required
def mover_candidato(id_candidato):
    """Chamada pelo JavaScript do Kanban quando um cartão muda de coluna."""
    buscar_meu_candidato(id_candidato)
    etapa = (request.get_json(silent=True) or {}).get('etapa')
    if etapa not in ETAPAS:
        abort(400)
    execute_query('UPDATE candidatos SET etapa = %s WHERE id_candidato = %s',
                  (etapa, id_candidato))
    return jsonify(ok=True)


@app.route('/admin/candidatos/<int:id_candidato>', methods=['GET', 'POST'])
@login_required
def ver_candidato(id_candidato):
    """Ficha do candidato: contato, DISC, respostas e o formulário da entrevista."""
    candidato = buscar_meu_candidato(id_candidato)

    if request.method == 'POST':
        entrevistado = request.form.get('entrevistado') == 'sim'
        data_entrevista = texto_ou_none('data_entrevista')
        etapa = request.form.get('etapa', '')
        parecer = texto_ou_none('parecer')

        erros = validar_entrevista(etapa, data_entrevista, parecer)
        if erros:
            mostrar_erros(erros)
        else:
            execute_query(
                'UPDATE candidatos '
                'SET entrevistado = %s, data_entrevista = %s, parecer = %s, etapa = %s '
                'WHERE id_candidato = %s',
                (entrevistado, data_entrevista, parecer, etapa, id_candidato),
            )
            flash(f'Perfil de {candidato["nome"]} atualizado.', 'success')
            return redirect(url_for('ver_candidato', id_candidato=id_candidato))

    return render_template('candidatos/candidato_detalhe.html', candidato=candidato,
                           PERFIS=PERFIS_DISC, DISC=DISC)


@app.route('/admin/candidatos/<int:id_candidato>/excluir', methods=['POST'])
@login_required
def excluir_candidato(id_candidato):
    """Exclusão lógica: o candidato vai para a lixeira e pode ser restaurado."""
    candidato = buscar_meu_candidato(id_candidato)
    execute_query('UPDATE candidatos SET deletado_em = NOW() WHERE id_candidato = %s',
                  (id_candidato,))
    flash(f'Candidato "{candidato["nome"]}" enviado para a lixeira.', 'success')
    return redirect(url_for('kanban', id_vaga=candidato['vaga_id']))


@app.route('/admin/candidatos/lixeira')
@login_required
def lixeira_candidatos():
    """Candidatos excluídos (deletado_em preenchido), do mais recente para o mais antigo."""
    filtro, params = filtro_vagas_visiveis()
    candidatos = execute_query(
        'SELECT c.id_candidato, c.nome, c.email, c.deletado_em, v.titulo AS vaga_titulo '
        'FROM candidatos c '
        'JOIN vagas v ON v.id_vaga = c.vaga_id'
        + filtro +
        ' AND c.deletado_em IS NOT NULL'
        ' ORDER BY c.deletado_em DESC',
        params,
        fetch=True,
    )
    return render_template('candidatos/candidatos_lixeira.html', candidatos=candidatos)


@app.route('/admin/candidatos/<int:id_candidato>/restaurar', methods=['POST'])
@login_required
def restaurar_candidato(id_candidato):
    """Tira o candidato da lixeira (deletado_em volta a ser NULL)."""
    candidato = buscar_meu_candidato(id_candidato, na_lixeira=True)
    execute_query('UPDATE candidatos SET deletado_em = NULL WHERE id_candidato = %s',
                  (id_candidato,))
    flash(f'Candidato "{candidato["nome"]}" restaurado.', 'success')
    return redirect(url_for('lixeira_candidatos'))


@app.route('/admin/candidatos/<int:id_candidato>/apagar', methods=['POST'])
@login_required
def apagar_candidato(id_candidato):
    """Exclusão definitiva, só a partir da lixeira.
    Atende o pedido de eliminação de dados previsto na LGPD."""
    candidato = buscar_meu_candidato(id_candidato, na_lixeira=True)
    execute_query('DELETE FROM candidatos WHERE id_candidato = %s', (id_candidato,))
    flash(f'Os dados de "{candidato["nome"]}" foram apagados definitivamente.', 'success')
    return redirect(url_for('lixeira_candidatos'))


# =============================================================================
# 6. ROTAS — PAINEL: USUÁRIOS (somente Gerência) — Capítulo 14
# =============================================================================
# O usuário aponta para um perfil (usuarios.perfil_id -> perfis.id_perfil).
# O <select> de perfis do formulário vem do banco, não de uma lista fixa no código.

@app.route('/admin/usuarios')
@gerencia_required
def listar_usuarios():
    """Lista de usuários. O JOIN com perfis traz o NOME do perfil, e não só o número."""
    usuarios = execute_query(
        'SELECT u.id_usuario, u.nome, u.email, u.ativo, u.celular, u.cidade, u.estado, '
        'p.nome AS perfil, COUNT(v.id_vaga) AS total_vagas '
        'FROM usuarios u '
        'JOIN perfis p ON p.id_perfil = u.perfil_id '
        'LEFT JOIN vagas v ON v.usuario_id = u.id_usuario '
        'GROUP BY u.id_usuario, u.nome, u.email, u.ativo, u.celular, u.cidade, u.estado, '
        'p.nome '
        'ORDER BY u.nome',
        fetch=True,
    )
    return render_template('usuarios/usuarios_lista.html', usuarios=usuarios)


def carregar_perfis():
    """Perfis para o <select> do formulário de usuário, em ordem alfabética."""
    return execute_query('SELECT id_perfil, nome FROM perfis ORDER BY nome', fetch=True)


def ler_formulario_usuario():
    """Junta os campos do formulário num dicionário.
    Texto com strip(); e-mail em minúsculas; senha sem strip (espaço pode fazer parte dela);
    campo opcional em branco vira None, para ser gravado como NULL."""
    formulario = request.form
    return {
        'nome': formulario.get('nome', '').strip(),
        'email': formulario.get('email', '').strip().lower(),
        'senha': formulario.get('senha', ''),
        'confirmacao': formulario.get('confirmacao', ''),
        'perfil_id': formulario.get('perfil_id', ''),
        'ativo': formulario.get('ativo') == 'sim',
        'celular': formulario.get('celular', '').strip() or None,
        'data_nascimento': formulario.get('data_nascimento', '').strip() or None,
        'cpf': formulario.get('cpf', '').strip() or None,
        'cep': formulario.get('cep', '').strip() or None,
        'endereco': formulario.get('endereco', '').strip() or None,
        'numero': formulario.get('numero', '').strip() or None,
        'complemento': formulario.get('complemento', '').strip() or None,
        'cidade': formulario.get('cidade', '').strip() or None,
        'estado': formulario.get('estado', '').strip() or None,
    }


def valores_para_gravar(dados):
    """Os 13 campos na ordem das colunas, já formatados como ficam gravados no banco."""
    return (
        dados['nome'],
        dados['email'],
        int(dados['perfil_id']),
        dados['ativo'],
        formatar_celular(dados['celular']),
        dados['data_nascimento'],
        formatar_cpf(dados['cpf']),
        formatar_cep(dados['cep']),
        dados['endereco'],
        dados['numero'],
        dados['complemento'],
        dados['cidade'],
        dados['estado'],
    )


def mostrar_formulario_usuario(dados, acao, id_usuario=None):
    """Mostra o formulário de usuário. As senhas nunca voltam para a tela,
    nem quando o formulário tem erro."""
    dados = {**dados, 'senha': '', 'confirmacao': ''}
    return render_template('usuarios/usuario_form.html', dados=dados, perfis=carregar_perfis(),
                           ufs=UFS, acao=acao, id_usuario=id_usuario)


@app.route('/admin/usuarios/inserir', methods=['GET', 'POST'])
@gerencia_required
def inserir_usuario():
    """Cadastro de usuário (Capítulo 14): valida, formata, gera o hash da senha e grava."""
    if request.method == 'GET':
        # Valores iniciais: usuário ativo e perfil Responsável já marcado
        responsavel = execute_one("SELECT id_perfil FROM perfis WHERE nome = 'Responsável'")
        dados = {
            'ativo': True,
            'perfil_id': responsavel['id_perfil'] if responsavel else '',
        }
        return mostrar_formulario_usuario(dados, 'criar')

    dados = ler_formulario_usuario()
    erros = validar_usuario(dados)
    if erros:
        mostrar_erros(erros)
        return mostrar_formulario_usuario(dados, 'criar')

    try:
        novo_id = execute_insert(
            'INSERT INTO usuarios (nome, email, perfil_id, ativo, celular, data_nascimento, '
            'cpf, cep, endereco, numero, complemento, cidade, estado, senha) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
            valores_para_gravar(dados) + (generate_password_hash(dados['senha']),),
        )
    except Error as erro:
        # 1062 = o UNIQUE do banco barrou (e-mail ou CPF gravado ao mesmo tempo por outra pessoa)
        if erro.errno == 1062:
            flash('Já existe um usuário com este e-mail ou este CPF.', 'danger')
            return mostrar_formulario_usuario(dados, 'criar')
        raise

    flash(f'Usuário "{dados["nome"]}" cadastrado (código {novo_id}).', 'success')
    return redirect(url_for('listar_usuarios'))


@app.route('/admin/usuarios/<int:id_usuario>/editar', methods=['GET', 'POST'])
@gerencia_required
def editar_usuario(id_usuario):
    """Edição de usuário. Senha em branco mantém a senha atual."""
    usuario = execute_one(
        'SELECT id_usuario, nome, email, perfil_id, ativo, celular, data_nascimento, cpf, '
        'cep, endereco, numero, complemento, cidade, estado '
        'FROM usuarios '
        'WHERE id_usuario = %s',
        (id_usuario,),
    )
    if usuario is None:
        abort(404)

    if request.method == 'GET':
        # O <input type="date"> espera o texto AAAA-MM-DD
        if usuario['data_nascimento']:
            usuario['data_nascimento'] = usuario['data_nascimento'].isoformat()
        return mostrar_formulario_usuario(usuario, 'editar', id_usuario)

    dados = ler_formulario_usuario()
    erros = validar_usuario(dados, id_usuario)

    # Evita que a Gerência tranque a si mesma fora do painel
    if id_usuario == usuario_logado()['id_usuario'] and not erros:
        perfil_escolhido = execute_one('SELECT nome FROM perfis WHERE id_perfil = %s',
                                       (int(dados['perfil_id']),))
        if perfil_escolhido['nome'] != 'Gerência' or not dados['ativo']:
            erros.append('Você não pode tirar o seu próprio acesso de Gerência '
                         'nem se desativar.')

    if erros:
        mostrar_erros(erros)
        return mostrar_formulario_usuario(dados, 'editar', id_usuario)

    try:
        execute_query(
            'UPDATE usuarios '
            'SET nome = %s, email = %s, perfil_id = %s, ativo = %s, celular = %s, '
            'data_nascimento = %s, cpf = %s, cep = %s, endereco = %s, numero = %s, '
            'complemento = %s, cidade = %s, estado = %s '
            'WHERE id_usuario = %s',
            valores_para_gravar(dados) + (id_usuario,),
        )
        if dados['senha']:
            execute_query('UPDATE usuarios SET senha = %s WHERE id_usuario = %s',
                          (generate_password_hash(dados['senha']), id_usuario))
    except Error as erro:
        if erro.errno == 1062:
            flash('Já existe um usuário com este e-mail ou este CPF.', 'danger')
            return mostrar_formulario_usuario(dados, 'editar', id_usuario)
        raise

    flash(f'Usuário "{dados["nome"]}" atualizado.', 'success')
    return redirect(url_for('listar_usuarios'))


@app.route('/admin/usuarios/<int:id_usuario>/excluir', methods=['POST'])
@gerencia_required
def excluir_usuario(id_usuario):
    """Exclui o usuário. Ninguém exclui a si mesmo, e quem tem vagas só pode ser desativado."""
    usuario = execute_one('SELECT id_usuario, nome FROM usuarios WHERE id_usuario = %s',
                          (id_usuario,))
    if usuario is None:
        abort(404)

    if id_usuario == usuario_logado()['id_usuario']:
        flash('Você não pode excluir o seu próprio usuário.', 'danger')
        return redirect(url_for('listar_usuarios'))

    linha = execute_one('SELECT COUNT(*) AS total FROM vagas WHERE usuario_id = %s',
                        (id_usuario,))
    if linha['total'] > 0:
        flash(f'"{usuario["nome"]}" é responsável por {linha["total"]} vaga(s). '
              'Desative o usuário em vez de excluir.', 'danger')
        return redirect(url_for('listar_usuarios'))

    try:
        execute_query('DELETE FROM usuarios WHERE id_usuario = %s', (id_usuario,))
        flash(f'Usuário "{usuario["nome"]}" excluído.', 'success')
    except Error as erro:
        if erro.errno == 1451:
            flash('Este usuário passou a ter vagas e não pode ser excluído. Desative-o.',
                  'danger')
        else:
            raise
    return redirect(url_for('listar_usuarios'))


# =============================================================================
# 6. ROTAS — PAINEL: PERFIS (somente Gerência) — Capítulos 12 e 13
# =============================================================================
# Gerência e Responsável são perfis do sistema (sistema = 1): o código usa o nome deles
# para dar permissão, então não podem ser renomeados nem excluídos.
# Perfis novos (ex.: "Recrutador RH") funcionam como Responsável.

@app.route('/admin/perfis')
@gerencia_required
def listar_perfis():
    """Lista de perfis com a quantidade de usuários de cada um."""
    perfis = execute_query(
        'SELECT p.id_perfil, p.nome, p.descricao, p.sistema, '
        'COUNT(u.id_usuario) AS total_usuarios '
        'FROM perfis p '
        'LEFT JOIN usuarios u ON u.perfil_id = p.id_perfil '
        'GROUP BY p.id_perfil, p.nome, p.descricao, p.sistema '
        'ORDER BY p.nome',
        fetch=True,
    )
    return render_template('perfis/perfis_lista.html', perfis=perfis)


@app.route('/admin/perfis/inserir', methods=['GET', 'POST'])
@gerencia_required
def inserir_perfil():
    """Cadastro de perfil."""
    nome = ''
    descricao = ''

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        descricao = request.form.get('descricao', '').strip() or None

        erros = validar_perfil(nome, descricao)
        if erros:
            mostrar_erros(erros)
        else:
            try:
                novo_id = execute_insert(
                    'INSERT INTO perfis (nome, descricao) VALUES (%s, %s)',
                    (nome, descricao),
                )
                flash(f'Perfil "{nome}" cadastrado (código {novo_id}).', 'success')
                return redirect(url_for('listar_perfis'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe um perfil com este nome.', 'danger')
                else:
                    raise

    return render_template('perfis/perfil_form.html', acao='criar', id_perfil=None,
                           nome=nome, descricao=descricao, sistema=False)


@app.route('/admin/perfis/<int:id_perfil>/editar', methods=['GET', 'POST'])
@gerencia_required
def editar_perfil(id_perfil):
    """Edição de perfil. Perfil do sistema mantém o nome; só a descrição muda."""
    perfil = execute_one(
        'SELECT id_perfil, nome, descricao, sistema FROM perfis WHERE id_perfil = %s',
        (id_perfil,),
    )
    if perfil is None:
        abort(404)

    nome = perfil['nome']
    descricao = perfil['descricao']

    if request.method == 'POST':
        if perfil['sistema']:
            nome = perfil['nome']
        else:
            nome = request.form.get('nome', '').strip()
        descricao = request.form.get('descricao', '').strip() or None

        erros = validar_perfil(nome, descricao, id_perfil)
        if erros:
            mostrar_erros(erros)
        else:
            try:
                execute_query(
                    'UPDATE perfis SET nome = %s, descricao = %s WHERE id_perfil = %s',
                    (nome, descricao, id_perfil),
                )
                flash(f'Perfil "{nome}" atualizado.', 'success')
                return redirect(url_for('listar_perfis'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe um perfil com este nome.', 'danger')
                else:
                    raise

    return render_template('perfis/perfil_form.html', acao='editar', id_perfil=id_perfil,
                           nome=nome, descricao=descricao, sistema=perfil['sistema'])


@app.route('/admin/perfis/<int:id_perfil>/excluir', methods=['POST'])
@gerencia_required
def excluir_perfil(id_perfil):
    """Exclui o perfil, desde que não seja do sistema e não esteja em uso."""
    perfil = execute_one(
        'SELECT id_perfil, nome, sistema FROM perfis WHERE id_perfil = %s',
        (id_perfil,),
    )
    if perfil is None:
        abort(404)

    if perfil['sistema']:
        flash(f'O perfil "{perfil["nome"]}" é usado pelo sistema e não pode ser excluído.',
              'danger')
        return redirect(url_for('listar_perfis'))

    # Contagem antes (mensagem amigável) + ON DELETE RESTRICT do banco (garantia final)
    linha = execute_one('SELECT COUNT(*) AS total FROM usuarios WHERE perfil_id = %s',
                        (id_perfil,))
    if linha['total'] > 0:
        flash(f'O perfil "{perfil["nome"]}" está em uso por {linha["total"]} usuário(s) '
              'e não pode ser excluído.', 'danger')
        return redirect(url_for('listar_perfis'))

    try:
        execute_query('DELETE FROM perfis WHERE id_perfil = %s', (id_perfil,))
        flash(f'Perfil "{perfil["nome"]}" excluído.', 'success')
    except Error as erro:
        if erro.errno == 1451:
            flash('O perfil passou a ser usado por algum usuário e não pode ser excluído.',
                  'danger')
        else:
            raise
    return redirect(url_for('listar_perfis'))


# =============================================================================
# Roda o servidor com "python app.py". O debug só liga com FLASK_DEBUG=1 no .env.
# =============================================================================
if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG') == '1')
