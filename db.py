import os

from dotenv import load_dotenv
from mysql.connector import Error, pooling

load_dotenv()

if os.getenv('DB_NAME') is None:
    raise RuntimeError('Não achei o arquivo .env. Copie o .env.example para .env '
                       'e preencha os dados do banco.')

CONFIGURACAO = {
    'host': os.getenv('DB_HOST', '127.0.0.1'),
    'port': int(os.getenv('DB_PORT', '3306')),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME'),
    'charset': 'utf8mb4',
    'collation': 'utf8mb4_unicode_ci',
    'time_zone': '-03:00',
    # Modo estrito: o banco recusa dado inválido em vez de cortar ou ajustar
    'sql_mode': (
        'STRICT_TRANS_TABLES,NO_ZERO_DATE,'
        'ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION'
    ),
    'use_pure': True,
}

# O pool deixa algumas conexões abertas e reaproveita entre as requisições.
pool = pooling.MySQLConnectionPool(pool_name='altamed_pool', pool_size=5, **CONFIGURACAO)


def execute_query(sql, params=None, fetch=False):
    """SELECT de várias linhas (fetch=True) ou UPDATE/DELETE (devolve quantas linhas mudaram)."""
    conexao = pool.get_connection()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        if fetch:
            return cursor.fetchall()
        conexao.commit()
        return cursor.rowcount
    except Error:
        conexao.rollback()
        raise
    finally:
        cursor.close()
        conexao.close()  # no pool, close() devolve a conexão em vez de fechar


def execute_one(sql, params=None):
    """SELECT de uma linha só. Devolve um dicionário ou None."""
    linhas = execute_query(sql, params, fetch=True)
    if linhas:
        return linhas[0]
    return None


def execute_insert(sql, params=None):
    """INSERT. Devolve o id gerado pelo AUTO_INCREMENT."""
    conexao = pool.get_connection()
    cursor = conexao.cursor()
    try:
        cursor.execute(sql, params)
        conexao.commit()
        return cursor.lastrowid
    except Error:
        conexao.rollback()
        raise
    finally:
        cursor.close()
        conexao.close()
