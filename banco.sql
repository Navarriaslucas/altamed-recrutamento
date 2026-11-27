-- =============================================================================
-- Banco do sistema de recrutamento do Grupo Altamed
-- =============================================================================
-- Importar no phpMyAdmin (aba Importar) SEM nenhum banco selecionado.
-- Pode ser importado de novo sem perder dados: tudo usa IF NOT EXISTS.
-- Já tinha o banco da versão anterior? Importe o atualizar_banco_cap14.sql.

-- Só tire o comentário da linha abaixo se quiser APAGAR tudo e começar do zero.
-- DROP DATABASE IF EXISTS altamed;

CREATE DATABASE IF NOT EXISTS altamed
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE altamed;

-- -----------------------------------------------------------------------------
-- PERFIS: o tipo de acesso de cada usuário do painel.
-- Vem antes de usuarios, porque usuarios aponta para ela (chave estrangeira).
-- sistema = 1 marca os perfis que o código usa para dar permissão
-- (Gerência e Responsável): eles não podem ser renomeados nem excluídos.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS perfis (
    id_perfil     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome          VARCHAR(100) NOT NULL UNIQUE,
    descricao     VARCHAR(255) NULL,
    sistema       TINYINT(1)   NOT NULL DEFAULT 0,
    criado_em     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Os dois perfis que o sistema precisa. INSERT IGNORE não duplica ao reimportar.
INSERT IGNORE INTO perfis (nome, descricao, sistema) VALUES
    ('Gerência', 'Vê todas as vagas e candidatos e cadastra usuários e perfis.', 1),
    ('Responsável', 'Cuida das próprias vagas e dos candidatos delas.', 1);

-- -----------------------------------------------------------------------------
-- USUARIOS: quem acessa o painel (Capítulo 14: cadastro relacional com perfil)
-- Só nome, e-mail, senha e perfil são obrigatórios. O resto aceita NULL.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario      BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome            VARCHAR(255) NOT NULL,
    email           VARCHAR(255) NOT NULL UNIQUE,
    senha           VARCHAR(255) NOT NULL,      -- guarda o HASH, nunca a senha
    perfil_id       BIGINT UNSIGNED NOT NULL,
    ativo           TINYINT(1)   NOT NULL DEFAULT 1,
    celular         VARCHAR(20)  NULL,          -- gravado como (14) 99999-9999
    data_nascimento DATE         NULL,
    cpf             VARCHAR(14)  NULL UNIQUE,   -- gravado como 000.000.000-00
    cep             VARCHAR(9)   NULL,          -- gravado como 00000-000
    endereco        VARCHAR(255) NULL,
    numero          VARCHAR(20)  NULL,
    complemento     VARCHAR(100) NULL,
    cidade          VARCHAR(100) NULL,
    estado          CHAR(2)      NULL,
    criado_em       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em   TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_usuarios_perfis FOREIGN KEY (perfil_id)
        REFERENCES perfis (id_perfil)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- -----------------------------------------------------------------------------
-- VAGAS: publicadas no mural. Cada vaga tem um responsável (usuario_id).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vagas (
    id_vaga       BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    titulo        VARCHAR(120) NOT NULL,
    area          VARCHAR(80)  NULL,
    modalidade    VARCHAR(80)  NULL,                  -- presencial, híbrido, cidade...
    descricao     TEXT NULL,
    requisitos    TEXT NULL,                          -- um item por linha
    atividades    TEXT NULL,                          -- um item por linha
    piso          VARCHAR(60)  NULL,
    status        VARCHAR(20)  NOT NULL DEFAULT 'aberta',   -- aberta, pausada ou encerrada
    usuario_id    BIGINT UNSIGNED NOT NULL,
    criado_em     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_vagas_usuarios FOREIGN KEY (usuario_id)
        REFERENCES usuarios (id_usuario)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- -----------------------------------------------------------------------------
-- CANDIDATOS: candidaturas recebidas pelo site
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS candidatos (
    id_candidato    BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    vaga_id         BIGINT UNSIGNED NOT NULL,
    nome            VARCHAR(120) NOT NULL,
    telefone        VARCHAR(30)  NOT NULL,
    email           VARCHAR(120) NOT NULL,
    etapa           VARCHAR(20)  NOT NULL DEFAULT 'Novo',
    entrevistado    TINYINT(1)   NOT NULL DEFAULT 0,
    data_entrevista DATE NULL,
    parecer         TEXT NULL,
    respostas       TEXT NULL,          -- questionário de cultura, em JSON
    disc_respostas  TEXT NULL,          -- respostas do teste DISC, em JSON
    disc_d          INT NULL,
    disc_i          INT NULL,
    disc_s          INT NULL,
    disc_c          INT NULL,
    lgpd_em         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,   -- quando aceitou a política
    criado_em       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em   TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deletado_em     DATETIME NULL,      -- NULL = ativo; com data = está na lixeira
    -- a mesma pessoa (e-mail) só se candidata uma vez a cada vaga
    CONSTRAINT uq_candidatos_vaga_email UNIQUE (vaga_id, email),
    CONSTRAINT fk_candidatos_vagas FOREIGN KEY (vaga_id)
        REFERENCES vagas (id_vaga)
        ON DELETE RESTRICT ON UPDATE CASCADE
);
