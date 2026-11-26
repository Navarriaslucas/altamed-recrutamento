from db import execute_one

# Rode com: python testar_conexao.py
info = execute_one('SELECT DATABASE() AS banco, VERSION() AS versao, NOW() AS agora')
print('Banco:', info['banco'])
print('Versão do servidor:', info['versao'])
print('Data e hora do banco:', info['agora'])

for tabela in ('usuarios', 'vagas', 'candidatos'):
    linha = execute_one('SELECT COUNT(*) AS total FROM ' + tabela)
    print(f'{tabela}: {linha["total"]} registro(s)')
