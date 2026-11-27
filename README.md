# Recrutamento — Grupo Altamed

Plataforma de recrutamento em Flask + MySQL: mural de vagas, candidatura (dados, questionário de cultura, teste DISC e aceite da LGPD) e painel administrativo.

## O que o sistema faz

- **Site público:** mural de vagas abertas, página da vaga e formulário de candidatura com o teste DISC.
- **Painel:** dashboard, cadastro e edição de vagas (pausar, encerrar ou excluir), Kanban por vaga e ficha de entrevista do candidato.
- **Candidatos:** lista com busca por nome ou e-mail, filtro por vaga e etapa, ordenação e paginação de 10 em 10.
- **Lixeira:** o candidato excluído vai para a lixeira (exclusão lógica com `deletado_em`) e pode ser restaurado. Pelo "Apagar de vez", os dados saem do banco, como pede a LGPD quando o candidato solicita.
- **Usuários (só a Gerência, capítulo 14):** cadastro com perfil escolhido numa lista que vem do banco, CPF conferido pelo dígito verificador, celular, data de nascimento e endereço com busca automática pelo CEP (ViaCEP, capítulo 14.1). Também dá para editar, trocar senha, desativar e excluir. Quem é responsável por alguma vaga não pode ser excluído, só desativado.
- **Perfis (só a Gerência):** cadastrar, editar e excluir tipos de acesso. Gerência e Responsável são perfis do sistema e não podem ser renomeados nem excluídos.
- **Permissões:** o responsável vê só as vagas dele; a Gerência vê todas.
- **Segurança:** senhas com hash, `CSRFProtect` em todos os formulários POST, SQL só com `%s` e páginas de erro 403, 404 e 500.

## Como rodar na sua máquina

1. Ligue o **MySQL** no painel do XAMPP.
2. No phpMyAdmin (`http://localhost/phpmyadmin`), aba **Importar**, sem nenhum banco selecionado, importe o `banco.sql`.
3. No terminal do VS Code, dentro da pasta do projeto:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

4. Abra o `.env` e preencha a `SECRET_KEY` (o comando para gerar uma está no próprio arquivo). Se o seu MySQL tiver senha, coloque em `DB_PASSWORD`.
5. Confira a conexão e crie o primeiro usuário da Gerência:

```
python testar_conexao.py
python criar_admin.py
```

6. (Opcional) Importe o `vagas_exemplo.sql` no phpMyAdmin para ter duas vagas no mural.

> **Já usava a versão anterior?** Importe uma vez o `atualizar_banco_cap14.sql`. Ele cria a tabela `perfis` e as colunas novas de `usuarios` sem apagar nada.
7. Suba o servidor:

```
python app.py
```

Abra http://127.0.0.1:5000 e entre em **Acesso Administrador**.

## Estrutura

```
altamed-recrutamento/
├── app.py              rotas e regras do sistema
├── db.py               conexão com o MySQL (pool + execute_query, execute_one, execute_insert)
├── banco.sql           criação do banco e das tabelas
├── atualizar_banco_cap14.sql  atualiza um banco da versão anterior
├── vagas_exemplo.sql   vagas de exemplo (opcional)
├── criar_admin.py      cria o primeiro usuário da Gerência
├── trocar_senha.py     troca a senha de um usuário (quem esqueceu a senha)
├── testar_conexao.py   testa a conexão com o banco
├── .env.example        modelo do .env (o .env de verdade não vai para o GitHub)
├── data/disc.json      26 perguntas e perfis do teste DISC
├── validacoes/         uma validação por tabela (vaga, usuário, perfil, candidato)
├── static/             CSS, JavaScript (Kanban, DISC, máscaras, ViaCEP, avisos) e logo
└── templates/
    ├── layout/
    │   ├── base.html          esqueleto, sem menu (login, agradecimento, erros)
    │   ├── base_site.html     menu superior (parte pública)
    │   └── base_painel.html   menu lateral (painel)
    ├── _flash.html            mensagens (include)
    ├── _modal_excluir.html    janela de confirmação (include)
    ├── 403.html, 404.html, 500.html
    ├── index.html, vaga.html, candidatura.html, obrigado.html, privacidade.html
    ├── login.html, dashboard.html
    ├── vagas/        vagas_lista, vaga_form, kanban
    ├── candidatos/   candidatos_lista, candidato_detalhe, candidatos_lixeira
    ├── usuarios/     usuarios_lista, usuario_form
    └── perfis/       perfis_lista, perfil_form
```

## Banco de dados

Quatro tabelas: `perfis`, `usuarios`, `vagas` e `candidatos`.
Cada usuário tem um perfil (`usuarios.perfil_id`), cada vaga pertence a um usuário (`vagas.usuario_id`) e cada candidatura pertence a uma vaga (`candidatos.vaga_id`).
Todas as consultas usam `%s` nos valores, nunca texto montado com f-string.

## Esqueci a senha

Com o `venv` ativo, rode o comando abaixo e informe o e-mail e a senha nova (ela não aparece enquanto você digita):

```
python trocar_senha.py
```
