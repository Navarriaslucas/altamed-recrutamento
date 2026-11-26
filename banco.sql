-- Banco do sistema de recrutamento do Grupo Altamed
-- Importar no phpMyAdmin (aba Importar) SEM nenhum banco selecionado.
-- Pode ser importado de novo sem perder dados: tudo usa IF NOT EXISTS.

-- Só tire o comentário da linha abaixo se quiser APAGAR tudo e começar do zero.
-- DROP DATABASE IF EXISTS altamed;

CREATE DATABASE IF NOT EXISTS altamed
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE altamed;

-- Quem acessa o painel: responsáveis pelas vagas e gerência
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario    BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome          VARCHAR(120) NOT NULL,
    email         VARCHAR(120) NOT NULL UNIQUE,
    senha         VARCHAR(255) NOT NULL,              -- hash, nunca a senha pura
    perfil        VARCHAR(30)  NOT NULL DEFAULT 'Responsável',
    ativo         TINYINT(1)   NOT NULL DEFAULT 1,
    criado_em     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Vagas publicadas no mural. Cada vaga tem um responsável (usuario_id).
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

-- Candidaturas recebidas pelo site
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
    disc_respostas  TEXT NULL,          -- notas do teste DISC, em JSON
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
