-- =============================================================================
-- Atualiza um banco criado ANTES do capítulo 14 (sem a tabela perfis).
-- Importar uma vez só no phpMyAdmin, sem banco selecionado.
-- Quem está criando o banco do zero não precisa deste arquivo: use o banco.sql.
-- =============================================================================

USE altamed;

-- 1) Cria a tabela perfis e os dois perfis do sistema
CREATE TABLE IF NOT EXISTS perfis (
    id_perfil     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome          VARCHAR(100) NOT NULL UNIQUE,
    descricao     VARCHAR(255) NULL,
    sistema       TINYINT(1)   NOT NULL DEFAULT 0,
    criado_em     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

INSERT IGNORE INTO perfis (nome, descricao, sistema) VALUES
    ('Gerência', 'Vê todas as vagas e candidatos e cadastra usuários e perfis.', 1),
    ('Responsável', 'Cuida das próprias vagas e dos candidatos delas.', 1);

-- 2) Novas colunas de usuarios (perfil_id começa vazio para poder ser preenchido)
ALTER TABLE usuarios
    MODIFY nome  VARCHAR(255) NOT NULL,
    MODIFY email VARCHAR(255) NOT NULL,
    ADD COLUMN perfil_id       BIGINT UNSIGNED NULL AFTER senha,
    ADD COLUMN celular         VARCHAR(20)  NULL AFTER ativo,
    ADD COLUMN data_nascimento DATE         NULL AFTER celular,
    ADD COLUMN cpf             VARCHAR(14)  NULL UNIQUE AFTER data_nascimento,
    ADD COLUMN cep             VARCHAR(9)   NULL AFTER cpf,
    ADD COLUMN endereco        VARCHAR(255) NULL AFTER cep,
    ADD COLUMN numero          VARCHAR(20)  NULL AFTER endereco,
    ADD COLUMN complemento     VARCHAR(100) NULL AFTER numero,
    ADD COLUMN cidade          VARCHAR(100) NULL AFTER complemento,
    ADD COLUMN estado          CHAR(2)      NULL AFTER cidade;

-- 3) Copia o perfil antigo (texto) para o novo perfil_id
UPDATE usuarios u
JOIN perfis p ON p.nome = u.perfil
SET u.perfil_id = p.id_perfil;

-- Quem tinha um perfil fora da lista vira Responsável
UPDATE usuarios
SET perfil_id = (SELECT id_perfil FROM perfis WHERE nome = 'Responsável')
WHERE perfil_id IS NULL;

-- 4) Agora perfil_id é obrigatório, ganha a chave estrangeira e a coluna antiga sai
ALTER TABLE usuarios
    MODIFY perfil_id BIGINT UNSIGNED NOT NULL,
    ADD CONSTRAINT fk_usuarios_perfis FOREIGN KEY (perfil_id)
        REFERENCES perfis (id_perfil)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    DROP COLUMN perfil;
