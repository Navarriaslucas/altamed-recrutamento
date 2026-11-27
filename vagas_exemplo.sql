-- Duas vagas de exemplo para testar o mural.
-- Importar DEPOIS do banco.sql e DEPOIS de rodar o criar_admin.py
-- (as vagas ficam no nome do primeiro usuário da Gerência).

USE altamed;

INSERT INTO vagas (titulo, area, modalidade, piso, descricao, requisitos, atividades, usuario_id)
SELECT 'Técnico(a) de Segurança do Trabalho', 'SST', 'Presencial', 'A combinar',
       'Atuar na gestão de riscos ocupacionais das empresas atendidas pelo Grupo Altamed.',
       'Curso técnico completo\nRegistro no MTE\nConhecimento das NRs',
       'Inspeções e laudos\nTreinamentos\nElaboração de PGR',
       u.id_usuario
FROM usuarios u JOIN perfis p ON p.id_perfil = u.perfil_id
WHERE p.nome = 'Gerência' ORDER BY u.id_usuario LIMIT 1;

INSERT INTO vagas (titulo, area, modalidade, piso, descricao, requisitos, atividades, usuario_id)
SELECT 'Atendente de Clínica Ocupacional', 'Atendimento', 'Presencial', 'A combinar',
       'Recepção e agendamento de exames ocupacionais.',
       'Ensino médio completo\nBoa comunicação',
       'Receber pacientes\nAgendar exames\nEmitir documentos',
       u.id_usuario
FROM usuarios u JOIN perfis p ON p.id_perfil = u.perfil_id
WHERE p.nome = 'Gerência' ORDER BY u.id_usuario LIMIT 1;
