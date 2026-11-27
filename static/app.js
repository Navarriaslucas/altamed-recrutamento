// =============================================================================
// JavaScript do sistema de recrutamento (carregado em todas as páginas)
// =============================================================================
// Cada parte só age se a página tiver os elementos dela, por isso o mesmo arquivo
// serve para o site e para o painel:
//   - menu do celular            - avisos (flash) que somem sozinhos
//   - teste DISC (mais/menos)    - números e barras do dashboard
//   - janela de exclusão         - máscaras de CPF, celular e CEP
//   - Kanban (arrastar cartões)  - mostrar/ocultar senha e busca de CEP
// =============================================================================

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
        const contador = document.getElementById('disc-count');
        contador.textContent = completas + ' de ' + perguntasDisc.length;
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


// =============================================================================
// VISUAL DO PAINEL
// =============================================================================

// ---------- Avisos (flash): botão de fechar e somem sozinhos depois de 6 s ----------
function fecharAviso(aviso) {
    aviso.classList.add('saindo');
    setTimeout(function () { aviso.remove(); }, 300);
}

document.querySelectorAll('.flash').forEach(function (aviso) {
    aviso.querySelector('.fechar').addEventListener('click', function () {
        fecharAviso(aviso);
    });
    // Mensagem de erro fica até a pessoa fechar; as outras somem sozinhas
    if (!aviso.classList.contains('danger')) {
        setTimeout(function () { fecharAviso(aviso); }, 6000);
    }
});


// ---------- Dashboard: números contam até o valor e as barras crescem ----------
document.querySelectorAll('[data-contar]').forEach(function (elemento) {
    const valorFinal = Number(elemento.dataset.contar);
    const sufixo = elemento.dataset.sufixo || '';
    const duracao = 700;
    const inicio = performance.now();

    function passo(agora) {
        const progresso = Math.min((agora - inicio) / duracao, 1);
        const valor = valorFinal * progresso;
        // Mostra casas decimais só quando o valor final tem (ex.: 12.5%)
        const texto = Number.isInteger(valorFinal) ? Math.round(valor) : valor.toFixed(1);
        elemento.textContent = String(texto).replace('.', ',') + sufixo;
        if (progresso < 1) {
            requestAnimationFrame(passo);
        }
    }
    requestAnimationFrame(passo);
});

document.querySelectorAll('.bar i').forEach(function (barra) {
    const larguraFinal = barra.style.width;   // vem do template
    barra.style.width = '0';
    requestAnimationFrame(function () {
        requestAnimationFrame(function () { barra.style.width = larguraFinal; });
    });
});


// ---------- Máscaras: CPF, celular/telefone e CEP enquanto a pessoa digita ----------
// O servidor também formata e valida; a máscara é só para ajudar quem digita.
const mascaras = {
    cpf: function (numeros) {
        return numeros.slice(0, 11)
            .replace(/(\d{3})(\d)/, '$1.$2')
            .replace(/(\d{3})\.(\d{3})(\d)/, '$1.$2.$3')
            .replace(/\.(\d{3})(\d{1,2})$/, '.$1-$2');
    },
    celular: function (numeros) {
        numeros = numeros.slice(0, 11);
        if (numeros.length <= 2) return numeros.replace(/(\d+)/, '($1');
        if (numeros.length <= 6) return numeros.replace(/(\d{2})(\d+)/, '($1) $2');
        if (numeros.length <= 10) return numeros.replace(/(\d{2})(\d{4})(\d+)/, '($1) $2-$3');
        return numeros.replace(/(\d{2})(\d{5})(\d+)/, '($1) $2-$3');
    },
    cep: function (numeros) {
        return numeros.slice(0, 8).replace(/(\d{5})(\d)/, '$1-$2');
    }
};

document.querySelectorAll('[data-mascara]').forEach(function (campo) {
    const aplicar = mascaras[campo.dataset.mascara];
    campo.addEventListener('input', function () {
        campo.value = aplicar(campo.value.replace(/\D/g, ''));
    });
});


// ---------- Mostrar / ocultar senha ----------
document.querySelectorAll('.mostrar-senha').forEach(function (botao) {
    botao.addEventListener('click', function () {
        const campo = botao.parentElement.querySelector('input');
        const escondida = campo.type === 'password';
        campo.type = escondida ? 'text' : 'password';
        botao.querySelector('.bi').className = escondida ? 'bi bi-eye-slash' : 'bi bi-eye';
        botao.setAttribute('aria-label', escondida ? 'Ocultar senha' : 'Mostrar senha');
    });
});


// ---------- Capítulo 14.1: consulta de CEP no ViaCEP ----------
// Preenche endereço, cidade e estado. É só uma ajuda: o formulário funciona sem
// internet e o servidor confere os campos do mesmo jeito.
async function buscarCep() {
    const aviso = document.getElementById('avisoCep');
    const cep = document.getElementById('cep').value.replace('-', '').trim();

    aviso.className = 'hint aviso-cep';
    if (cep.length !== 8) {
        aviso.textContent = 'Digite os 8 números do CEP.';
        aviso.classList.add('erro');
        return;
    }

    aviso.textContent = 'Buscando...';
    try {
        const resposta = await fetch('https://viacep.com.br/ws/' + cep + '/json/');
        const dados = await resposta.json();

        if (dados.erro) {
            aviso.textContent = 'CEP não encontrado.';
            aviso.classList.add('erro');
            return;
        }

        document.getElementById('endereco').value = dados.logradouro;
        document.getElementById('cidade').value = dados.localidade;
        document.getElementById('estado').value = dados.uf;
        aviso.textContent = 'Endereço preenchido. Confira e informe o número.';
        aviso.classList.add('ok');
        document.getElementById('numero').focus();
    } catch (erro) {
        aviso.textContent =
            'Não foi possível consultar o CEP agora. Preencha o endereço à mão.';
        aviso.classList.add('erro');
    }
}
