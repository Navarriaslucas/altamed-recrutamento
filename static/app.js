// ---------- Menu do celular (abre e fecha) ----------
document.querySelectorAll('[data-toggle]').forEach(function (botao) {
    botao.addEventListener('click', function () {
        const menu = document.querySelector(botao.dataset.toggle);
        menu.classList.toggle('open');
        botao.setAttribute('aria-expanded', menu.classList.contains('open'));
    });
});


// ---------- Teste DISC: avisa nota repetida e mostra o progresso ----------
const perguntasDisc = document.querySelectorAll('.disc-q');

function conferirDisc() {
    let completas = 0;

    perguntasDisc.forEach(function (pergunta) {
        const notas = [...pergunta.querySelectorAll('select')]
            .map(function (campo) { return campo.value; })
            .filter(Boolean);
        const repetiu = new Set(notas).size !== notas.length;

        pergunta.classList.toggle('erro', repetiu);
        if (notas.length === 4 && !repetiu) {
            completas++;
        }
    });

    const barra = document.getElementById('disc-prog');
    if (barra) {
        barra.style.width = (100 * completas / perguntasDisc.length) + '%';
        document.getElementById('disc-count').textContent = completas + ' de ' + perguntasDisc.length;
    }
}

document.querySelectorAll('.disc-q select').forEach(function (campo) {
    campo.addEventListener('change', conferirDisc);
});
conferirDisc();


// ---------- Janela de confirmação de exclusão ----------
const modalExcluir = document.getElementById('modalExcluir');

document.querySelectorAll('[data-excluir]').forEach(function (botao) {
    botao.addEventListener('click', function () {
        document.getElementById('formExcluir').action = botao.dataset.excluir;
        // textContent não interpreta HTML, então nomes com aspas ou < > aparecem certinho
        document.getElementById('nomeExcluir').textContent = botao.dataset.nome;
        document.getElementById('avisoExcluir').textContent = botao.dataset.aviso || '';
        modalExcluir.showModal();
    });
});

document.querySelectorAll('[data-fechar-modal]').forEach(function (botao) {
    botao.addEventListener('click', function () {
        modalExcluir.close();
    });
});


// ---------- Kanban: arrastar o cartão muda a etapa do candidato ----------
const tokenCsrf = document.querySelector('meta[name="csrf-token"]').content;
let cartaoArrastado = null;

function atualizarContadores() {
    document.querySelectorAll('.col').forEach(function (coluna) {
        coluna.querySelector('.n').textContent = coluna.querySelectorAll('.kcard').length;
    });
}

document.querySelectorAll('.kcard').forEach(function (cartao) {
    cartao.addEventListener('dragstart', function (evento) {
        cartaoArrastado = cartao;
        cartao.classList.add('dragging');
        evento.dataTransfer.setData('text/plain', cartao.dataset.url);
    });
    cartao.addEventListener('dragend', function () {
        cartao.classList.remove('dragging');
        cartaoArrastado = null;
    });
});

document.querySelectorAll('.col').forEach(function (coluna) {
    coluna.addEventListener('dragover', function (evento) {
        evento.preventDefault();
        coluna.classList.add('over');
    });
    coluna.addEventListener('dragleave', function () {
        coluna.classList.remove('over');
    });
    coluna.addEventListener('drop', async function (evento) {
        evento.preventDefault();
        coluna.classList.remove('over');
        if (!cartaoArrastado) {
            return;
        }

        const cartao = cartaoArrastado;
        const listaAnterior = cartao.parentElement;
        coluna.querySelector('.lista').appendChild(cartao);

        const resposta = await fetch(cartao.dataset.url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': tokenCsrf
            },
            body: JSON.stringify({ etapa: coluna.dataset.etapa })
        });

        if (!resposta.ok) {
            listaAnterior.appendChild(cartao);
            alert('Não foi possível mover o candidato. Tente novamente.');
        }
        atualizarContadores();
    });
});
