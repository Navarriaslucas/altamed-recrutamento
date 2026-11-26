# Recrutamento — Grupo Altamed

Plataforma de recrutamento em Flask + MySQL: mural de vagas, candidatura (dados, questionário de cultura, teste DISC e aceite da LGPD) e painel administrativo (dashboard, Kanban por vaga e usuários).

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
├── vagas_exemplo.sql   vagas de exemplo (opcional)
├── criar_admin.py      cria o primeiro usuário da Gerência
├── testar_conexao.py   testa a conexão com o banco
├── .env.example        modelo do .env (o .env de verdade não vai para o GitHub)
├── data/disc.json      26 perguntas e perfis do teste DISC
├── static/             CSS, JavaScript (Kanban e DISC) e logo
└── templates/
    ├── base.html        sem menu (login, agradecimento)
    ├── base_top.html    menu superior (parte pública)
    └── base_admin.html  menu lateral (painel)
```

## Banco de dados

Três tabelas: `usuarios`, `vagas` e `candidatos`.
Cada vaga pertence a um usuário (`vagas.usuario_id`) e cada candidatura pertence a uma vaga (`candidatos.vaga_id`).
Todas as consultas usam `%s` nos valores, nunca texto montado com f-string.
