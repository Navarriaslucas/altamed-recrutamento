import json
import os
import secrets
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from mysql.connector import Error
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute_insert, execute_one, execute_query

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY')
if not app.secret_key:
    raise RuntimeError('Defina a SECRET_KEY no arquivo .env (veja o .env.example).')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'


# =========================================================
# DADOS FIXOS
# =========================================================

# Perguntas e perfis do teste DISC (extraídos da planilha)
caminho_disc = os.path.join(os.path.dirname(__file__), 'data', 'disc.json')
with open(caminho_disc, encoding='utf-8') as arquivo:
    DISC = json.load(arquivo)

PERFIS_DISC = {'D': 'Dominante', 'I': 'Influente', 'S': 'Estável', 'C': 'Condescendente'}

ETAPAS = ['Novo', 'Triagem', 'Entrevista', 'Teste', 'Aprovado', 'Reprovado']
STATUS_VAGA = ['aberta', 'pausada', 'encerrada']
PERFIS_USUARIO = ['Responsável', 'Gerência']

UNIDADES = [
    ('Campinas', '(19) 2515-4878'),
    ('São Paulo', '(11) 3082-2222'),
    ('Valinhos', '(19) 3517-9797'),
    ('Barra Bonita', '(14) 98807-4628'),
]

# Questionário de cultura: 'mc' = múltipla escolha, 'texto' = resposta livre
PERGUNTAS = [
    {
        'id': 'q1', 'tipo': 'mc',
        'texto': 'Um colega comete um erro que pode afetar a segurança de um paciente. O que você faz?',
        'opcoes': ['Aviso o colega e a liderança imediatamente', 'Espero ver se alguém percebe',
                   'Corrijo sozinho sem avisar ninguém', 'Não é minha responsabilidade'],
    },
    {
        'id': 'q2', 'tipo': 'mc',
        'texto': 'O que mais pesa na sua rotina de trabalho?',
        'opcoes': ['Cuidado com as pessoas', 'Cumprir prazos a qualquer custo',
                   'Autonomia total', 'Reconhecimento individual'],
    },
    {
        'id': 'q3', 'tipo': 'mc',
        'texto': 'Diante de uma norma de segurança que você considera burocrática:',
        'opcoes': ['Sigo e proponho melhorias pelos canais certos', 'Sigo só quando estou sendo observado',
                   'Ignoro se atrapalhar a produtividade', 'Sigo sem questionar nada'],
    },
    {
        'id': 'q4', 'tipo': 'mc',
        'texto': 'Como você prefere trabalhar?',
        'opcoes': ['Em equipe, dividindo responsabilidades', 'Sozinho, sem interferência',
                   'Sob supervisão constante', 'Depende do dia'],
    },
    {
        'id': 'q5', 'tipo': 'mc',
        'texto': 'Um cliente está insatisfeito com o atendimento. Você:',
        'opcoes': ['Escuto, resolvo ou encaminho com retorno ao cliente', 'Explico que seguimos o procedimento',
                   'Passo para outra pessoa', 'Evito o contato'],
    },
    {
        'id': 'q6', 'tipo': 'texto',
        'texto': 'Por que você quer trabalhar com saúde ocupacional no Grupo Altamed?',
    },
    {
        'id': 'q7', 'tipo': 'texto',
        'texto': 'Conte uma situação em que você agiu com responsabilidade e cuidado com outras pessoas.',
    },
]


# =========================================================
# FUNÇÕES DE APOIO
# =========================================================

def calcular_disc(form):
    """Lê as notas de 1 a 4 de cada opção (name=disc_<pergunta>_<letra>) e soma por perfil.
    Devolve ((respostas, totais), None) ou (None, mensagem_de_erro)."""
    respostas = {}
    totais = {'D': 0, 'I': 0, 'S': 0, 'C': 0}

    for pergunta in DISC['perguntas']:
        notas = {}
        for opcao in pergunta['opcoes']:
            valor = form.get(f"disc_{pergunta['n']}_{opcao['letra']}", '')
            if valor not in ('1', '2', '3', '4'):
                return None, f"Teste DISC: dê uma nota de 1 a 4 para cada opção da pergunta {pergunta['n']}."
            notas[opcao['letra']] = int(valor)
            totais[opcao['perfil']] += int(valor)

        if sorted(notas.values()) != [1, 2, 3, 4]:
            return None, f"Teste DISC, pergunta {pergunta['n']}: use cada número (1, 2, 3 e 4) uma única vez, sem empates."
        respostas[str(pergunta['n'])] = notas

    return (respostas, totais), None


def preparar_candidato(candidato):
    """Acrescenta ao dicionário que veio do banco os dados calculados do DISC e do questionário."""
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
    candidato['lista_respostas'] = [(p['texto'], respostas.get(p['id'], '—')) for p in PERGUNTAS]
    return candidato


def texto_ou_none(campo):
    """Campo opcional vazio vira NULL no banco."""
    return request.form.get(campo, '').strip() or None


# =========================================================
# SEGURANÇA: LOGIN, PERMISSÃO E CSRF
# =========================================================

def usuario_logado():
    """Devolve o usuário da sessão (ou None). Consulta o banco uma vez por requisição."""
    if 'usuario' not in g:
        g.usuario = None
        id_usuario = session.get('id_usuario')
        if id_usuario:
            g.usuario = execute_one(
                'SELECT id_usuario, nome, email, perfil, ativo FROM usuarios WHERE id_usuario = %s',
                (id_usuario,),
            )
    return g.usuario


def login_required(funcao):
    @wraps(funcao)
    def verificar(*args, **kwargs):
        usuario = usuario_logado()
        if not usuario or not usuario['ativo']:
            return redirect(url_for('login'))
        return funcao(*args, **kwargs)
    return verificar


def gerencia_required(funcao):
    @wraps(funcao)
    @login_required
    def verificar(*args, **kwargs):
        if usuario_logado()['perfil'] != 'Gerência':
            abort(403)
        return funcao(*args, **kwargs)
    return verificar


@app.before_request
def conferir_csrf():
    session.setdefault('csrf', secrets.token_hex(16))
    if request.method == 'POST':
        token = request.form.get('csrf') or request.headers.get('X-CSRF')
        if not token or not secrets.compare_digest(token, session['csrf']):
            abort(400)


@app.context_processor
def variaveis_dos_templates():
    return {
        'me': usuario_logado(),
        'csrf_token': session.get('csrf'),
        'ETAPAS': ETAPAS,
        'ano': datetime.now().year,
        'UNIDADES_RODAPE': UNIDADES,
    }


def buscar_minha_vaga(id_vaga):
    """Busca a vaga e confere se ela é do usuário logado (404 se não existe, 403 se é de outro)."""
    vaga = execute_one(
        'SELECT id_vaga, titulo, area, modalidade, descricao, requisitos, atividades, piso, status, usuario_id '
        'FROM vagas WHERE id_vaga = %s',
        (id_vaga,),
    )
    if vaga is None:
        abort(404)
    if vaga['usuario_id'] != usuario_logado()['id_usuario']:
        abort(403)
    return vaga


def buscar_meu_candidato(id_candidato):
    """Busca o candidato junto com a vaga e confere se a vaga é do usuário logado."""
    candidato = execute_one(
        'SELECT c.*, v.titulo AS vaga_titulo, v.usuario_id '
        'FROM candidatos c JOIN vagas v ON v.id_vaga = c.vaga_id '
        'WHERE c.id_candidato = %s',
        (id_candidato,),
    )
    if candidato is None:
        abort(404)
    if candidato['usuario_id'] != usuario_logado()['id_usuario']:
        abort(403)
    return preparar_candidato(candidato)


# =========================================================
# PARTE PÚBLICA
# =========================================================

@app.route('/')
def index():
    vagas = execute_query(
        "SELECT id_vaga, titulo, area, modalidade, descricao, piso FROM vagas "
        "WHERE status = 'aberta' ORDER BY criado_em DESC, id_vaga DESC",
        fetch=True,
    )
    return render_template('index.html', vagas=vagas, UNIDADES=UNIDADES)


@app.route('/vagas/<int:id_vaga>')
def vaga(id_vaga):
    vaga_encontrada = execute_one(
        "SELECT id_vaga, titulo, area, modalidade, descricao, requisitos, atividades, piso "
        "FROM vagas WHERE id_vaga = %s AND status = 'aberta'",
        (id_vaga,),
    )
    if vaga_encontrada is None:
        abort(404)
    return render_template('vaga.html', v=vaga_encontrada)


@app.route('/vagas/<int:id_vaga>/candidatar', methods=['GET', 'POST'])
def candidatar(id_vaga):
    vaga_encontrada = execute_one(
        "SELECT id_vaga, titulo FROM vagas WHERE id_vaga = %s AND status = 'aberta'",
        (id_vaga,),
    )
    if vaga_encontrada is None:
        abort(404)

    if request.method == 'POST':
        form = request.form
        if not form.get('lgpd'):
            flash('É necessário aceitar a política de privacidade para enviar.', 'erro')
        elif not all(form.get(campo, '').strip() for campo in ('nome', 'telefone', 'email')):
            flash('Preencha nome, telefone e e-mail.', 'erro')
        elif any(not form.get(p['id'], '').strip() for p in PERGUNTAS):
            flash('Responda todas as perguntas do questionário.', 'erro')
        else:
            disc, erro = calcular_disc(form)
            if erro:
                flash(erro, 'erro')
            else:
                respostas_disc, totais = disc
                respostas = {p['id']: form[p['id']].strip() for p in PERGUNTAS}
                execute_insert(
                    'INSERT INTO candidatos (vaga_id, nome, telefone, email, respostas, disc_respostas, '
                    'disc_d, disc_i, disc_s, disc_c) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
                    (
                        id_vaga,
                        form['nome'].strip(),
                        form['telefone'].strip(),
                        form['email'].strip().lower(),
                        json.dumps(respostas, ensure_ascii=False),
                        json.dumps(respostas_disc),
                        totais['D'], totais['I'], totais['S'], totais['C'],
                    ),
                )
                return redirect(url_for('obrigado'))

    return render_template('candidatura.html', v=vaga_encontrada, perguntas=PERGUNTAS,
                           disc=DISC['perguntas'], form=request.form)


@app.route('/obrigado')
def obrigado():
    return render_template('obrigado.html')


@app.route('/privacidade')
def privacidade():
    return render_template('privacidade.html')


# =========================================================
# LOGIN
# =========================================================

@app.route('/admin/login', methods=['GET', 'POST'])
def login():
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
        flash('E-mail ou senha incorretos.', 'erro')
    return render_template('login.html')


@app.route('/admin/sair', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('index'))


# =========================================================
# PAINEL: DASHBOARD E VAGAS
# =========================================================

@app.route('/admin')
@login_required
def dashboard():
    id_usuario = usuario_logado()['id_usuario']

    vagas = execute_query(
        'SELECT v.id_vaga, v.titulo, v.status, COUNT(c.id_candidato) AS total_candidatos '
        'FROM vagas v LEFT JOIN candidatos c ON c.vaga_id = v.id_vaga '
        'WHERE v.usuario_id = %s '
        'GROUP BY v.id_vaga, v.titulo, v.status, v.criado_em '
        'ORDER BY v.criado_em DESC',
        (id_usuario,),
        fetch=True,
    )

    linhas_etapa = execute_query(
        'SELECT c.etapa, COUNT(*) AS total '
        'FROM candidatos c JOIN vagas v ON v.id_vaga = c.vaga_id '
        'WHERE v.usuario_id = %s GROUP BY c.etapa',
        (id_usuario,),
        fetch=True,
    )
    por_etapa = {etapa: 0 for etapa in ETAPAS}
    for linha in linhas_etapa:
        por_etapa[linha['etapa']] = linha['total']

    total = sum(por_etapa.values())
    if total:
        conversao = round(100 * por_etapa['Aprovado'] / total, 1)
    else:
        conversao = 0
    abertas = sum(1 for v in vagas if v['status'] == 'aberta')

    return render_template('dashboard.html', abertas=abertas, total=total, conv=conversao,
                           por_etapa=por_etapa, vagas=vagas)


@app.route('/admin/vagas')
@login_required
def vagas_admin():
    vagas = execute_query(
        'SELECT v.id_vaga, v.titulo, v.area, v.modalidade, v.status, '
        'COUNT(c.id_candidato) AS total_candidatos '
        'FROM vagas v LEFT JOIN candidatos c ON c.vaga_id = v.id_vaga '
        'WHERE v.usuario_id = %s '
        'GROUP BY v.id_vaga, v.titulo, v.area, v.modalidade, v.status, v.criado_em '
        'ORDER BY v.criado_em DESC',
        (usuario_logado()['id_usuario'],),
        fetch=True,
    )
    return render_template('vagas_admin.html', vagas=vagas)


@app.route('/admin/vagas/nova', methods=['GET', 'POST'])
@app.route('/admin/vagas/<int:id_vaga>/editar', methods=['GET', 'POST'])
@login_required
def vaga_form(id_vaga=None):
    if id_vaga:
        vaga_atual = buscar_minha_vaga(id_vaga)
    else:
        vaga_atual = {'id_vaga': None, 'titulo': '', 'area': '', 'modalidade': '', 'piso': '',
                      'descricao': '', 'requisitos': '', 'atividades': ''}

    if request.method == 'POST':
        campos = ('titulo', 'area', 'modalidade', 'piso', 'descricao', 'requisitos', 'atividades')
        for campo in campos:
            vaga_atual[campo] = texto_ou_none(campo)

        if not vaga_atual['titulo']:
            flash('Informe o título da vaga.', 'erro')
        else:
            valores = tuple(vaga_atual[campo] for campo in campos)
            if id_vaga:
                execute_query(
                    'UPDATE vagas SET titulo = %s, area = %s, modalidade = %s, piso = %s, '
                    'descricao = %s, requisitos = %s, atividades = %s WHERE id_vaga = %s',
                    valores + (id_vaga,),
                )
            else:
                execute_insert(
                    'INSERT INTO vagas (titulo, area, modalidade, piso, descricao, requisitos, atividades, usuario_id) '
                    'VALUES (%s, %s, %s, %s, %s, %s, %s, %s)',
                    valores + (usuario_logado()['id_usuario'],),
                )
            flash('Vaga salva.', 'ok')
            return redirect(url_for('vagas_admin'))

    return render_template('vaga_form.html', v=vaga_atual)


@app.route('/admin/vagas/<int:id_vaga>/status', methods=['POST'])
@login_required
def vaga_status(id_vaga):
    buscar_minha_vaga(id_vaga)
    novo_status = request.form.get('status')
    mensagens = {'aberta': 'Vaga reaberta.', 'pausada': 'Vaga pausada.', 'encerrada': 'Vaga encerrada.'}

    if novo_status in STATUS_VAGA:
        execute_query('UPDATE vagas SET status = %s WHERE id_vaga = %s', (novo_status, id_vaga))
        flash(mensagens[novo_status], 'ok')
    return redirect(url_for('vagas_admin'))


@app.route('/admin/vagas/<int:id_vaga>/kanban')
@login_required
def kanban(id_vaga):
    vaga_atual = buscar_minha_vaga(id_vaga)
    candidatos = execute_query(
        'SELECT id_candidato, nome, email, etapa, entrevistado, disc_d, disc_i, disc_s, disc_c '
        'FROM candidatos WHERE vaga_id = %s ORDER BY criado_em, id_candidato',
        (id_vaga,),
        fetch=True,
    )
    colunas = {etapa: [] for etapa in ETAPAS}
    for candidato in candidatos:
        colunas[candidato['etapa']].append(preparar_candidato(candidato))

    return render_template('kanban.html', v=vaga_atual, cols=colunas)


# =========================================================
# PAINEL: CANDIDATOS
# =========================================================

@app.route('/admin/candidatos/<int:id_candidato>/etapa', methods=['POST'])
@login_required
def mover(id_candidato):
    """Chamada pelo JavaScript do Kanban quando um cartão muda de coluna."""
    buscar_meu_candidato(id_candidato)
    etapa = (request.get_json(silent=True) or {}).get('etapa')
    if etapa not in ETAPAS:
        abort(400)
    execute_query('UPDATE candidatos SET etapa = %s WHERE id_candidato = %s', (etapa, id_candidato))
    return jsonify(ok=True)


@app.route('/admin/candidatos/<int:id_candidato>', methods=['GET', 'POST'])
@login_required
def candidato(id_candidato):
    candidato_atual = buscar_meu_candidato(id_candidato)

    if request.method == 'POST':
        entrevistado = request.form.get('entrevistado') == 'sim'
        parecer = texto_ou_none('parecer')

        etapa = request.form.get('etapa')
        if etapa not in ETAPAS:
            etapa = candidato_atual['etapa']

        data_entrevista = texto_ou_none('data_entrevista')
        if data_entrevista:
            try:
                datetime.strptime(data_entrevista, '%Y-%m-%d')
            except ValueError:
                data_entrevista = None

        execute_query(
            'UPDATE candidatos SET entrevistado = %s, data_entrevista = %s, parecer = %s, etapa = %s '
            'WHERE id_candidato = %s',
            (entrevistado, data_entrevista, parecer, etapa, id_candidato),
        )
        flash('Perfil atualizado.', 'ok')
        return redirect(url_for('candidato', id_candidato=id_candidato))

    return render_template('candidato.html', c=candidato_atual, PERFIS=PERFIS_DISC, DISC=DISC)


# =========================================================
# PAINEL: USUÁRIOS (somente Gerência)
# =========================================================

@app.route('/admin/usuarios')
@gerencia_required
def usuarios():
    lista = execute_query(
        'SELECT u.id_usuario, u.nome, u.email, u.perfil, u.ativo, COUNT(v.id_vaga) AS total_vagas '
        'FROM usuarios u LEFT JOIN vagas v ON v.usuario_id = u.id_usuario '
        'GROUP BY u.id_usuario, u.nome, u.email, u.perfil, u.ativo '
        'ORDER BY u.nome',
        fetch=True,
    )
    return render_template('usuarios.html', users=lista)


@app.route('/admin/usuarios/novo', methods=['GET', 'POST'])
@gerencia_required
def usuario_novo():
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        email = request.form.get('email', '').strip().lower()
        senha = request.form.get('senha', '')
        perfil = request.form.get('perfil', '')
        ativo = request.form.get('ativo') == 'on'

        if not nome or not email or len(senha) < 8:
            flash('Informe nome, e-mail e uma senha com pelo menos 8 caracteres.', 'erro')
        elif not email.endswith('@grupoaltamed.com.br'):
            flash('Use um e-mail @grupoaltamed.com.br.', 'erro')
        elif perfil not in PERFIS_USUARIO:
            flash('Escolha um perfil válido.', 'erro')
        else:
            try:
                execute_insert(
                    'INSERT INTO usuarios (nome, email, senha, perfil, ativo) VALUES (%s, %s, %s, %s, %s)',
                    (nome, email, generate_password_hash(senha), perfil, ativo),
                )
                flash('Usuário cadastrado.', 'ok')
                return redirect(url_for('usuarios'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe um usuário com este e-mail.', 'erro')
                else:
                    raise

    return render_template('usuario_form.html')


if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG') == '1')
