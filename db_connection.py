# db_connection.py
import psycopg2

# Mantém a conexão global para ser reutilizada, assim como no seu exemplo Java.
conn = None

def get_conn():
    """
    Estabelece e retorna a conexão com o banco de dados PostgreSQL.
    Reutiliza a conexão se ela já estiver aberta.
    """
    global conn
    try:
        if conn is None or conn.closed:
            # Usa exatamente as mesmas credenciais do seu código Java.
            # conn = psycopg2.connect(
            #     host="maglev.proxy.rlwy.net",
            #     port="46549",
            #     dbname="railway",
            #     user="postgres",
            #     password="AgtuiEbNAzEmCGjDoyHDNeFrjEOxthlv"
            # )
            conn = psycopg2.connect(
                host="localhost",
                port="5432",
                dbname="railway",
                user="postgres",
                password="aluno"
            )
        return conn
    except psycopg2.OperationalError as e:
        # Lança um erro claro se a conexão falhar.
        raise RuntimeError(f"Erro de conexão com banco de dados: {e}")

def close_connection():
    """Fecha a conexão com o banco se ela estiver aberta."""
    global conn
    if conn and not conn.closed:
        conn.close()
        print("\nConexão com o banco de dados fechada.")