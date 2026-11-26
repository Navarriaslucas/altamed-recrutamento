// ---------- Menu do celular (abre e fecha) ----------
document.querySelectorAll('[data-toggle]').forEach(function (botao) {
    botao.addEventListener('click', function () {
        const menu = document.querySelector(botao.dataset.toggle);
        menu.classList.toggle('open');
        botao.setAttribute('aria-expanded', menu.classList.contains('open'));
    });
});


// ---------- Teste DISC: uma opção "mais" e uma "menos" por pergunta ----------
const perguntasDisc = document.querySelectorAll('.disc-q');

function conferirDisc() {
    let completas = 0;

    perguntasDisc.forEach(function (pergunta) {
        const mais = pergunta.querySelector('input[name$="_mais"]:checked');
        const menos = pergunta.querySelector('input[name$="_menos"]:checked');
        if (mais && menos) {
            completas++;
        }
    });

    const barra = document.getElementById('disc-prog');
    if (barra) {
        barra.style.width = (100 * completas / perguntasDisc.length) + '%';
        document.getElementById('disc-count').textContent = completas + ' de ' + perguntasDisc.length;
    }
}

document.querySelectorAll('.disc-q input[type="radio"]').forEach(function (campo) {
    campo.addEventListener('change', function () {
        // Se a mesma opção for marcada nas duas colunas, desmarca a outra coluna
        const linha = campo.closest('.disc-opt');
        linha.querySelectorAll('input[type="radio"]').forEach(function (outro) {
            if (outro !== campo) {
                outro.checked = false;
            }
        });
        conferirDisc();
    });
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
