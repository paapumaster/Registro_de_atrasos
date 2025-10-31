import pymysql
import logging

# Configuración de conexión (ajusta según tu MySQL)
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root",
    "database": "registrodeatrasos",
    "cursorclass": pymysql.cursors.DictCursor,
    "autocommit": True
}

class Database:
    def __init__(self):
        self.conn = None
        self.connect()

    def connect(self):
        try:
            self.conn = pymysql.connect(**DB_CONFIG)
            logging.info("✅ Conexión MySQL establecida")
        except Exception as e:
            logging.error(f"❌ Error conectando a MySQL: {e}")
            self.conn = None

    def disconnect(self):
        if self.conn:
            self.conn.close()
            logging.info("🔌 Conexión MySQL cerrada")

    def execute_query(self, query, params=None, fetch=False):
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(query, params)
                if fetch:
                    return cursor.fetchall()
                return None
        except Exception as e:
            logging.error(f"Error ejecutando query: {e}\nQuery: {query}")
            return None

    def execute_insert(self, query, params=None):
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(query, params)
                return cursor.lastrowid
        except Exception as e:
            logging.error(f"Error insertando en DB: {e}\nQuery: {query}")
            return None


# Instancia global
db = Database()


# -----------------------------
# Inicialización de base de datos
# -----------------------------
def init_database():
    try:
        # Crear base de datos si no existe
        temp_conn = pymysql.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True
        )
        with temp_conn.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']} CHARACTER SET utf8mb4 COLLATE utf8mb4_spanish_ci;")
        temp_conn.close()

        # Crear tablas si no existen
        db.execute_query("""
            CREATE TABLE IF NOT EXISTS estudiantes (
                id INT PRIMARY KEY AUTO_INCREMENT,
                rut VARCHAR(12) UNIQUE NOT NULL,
                nombre VARCHAR(100),
                curso VARCHAR(50),
                creado_en DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute_query("""
            CREATE TABLE IF NOT EXISTS atrasos (
                id INT PRIMARY KEY AUTO_INCREMENT,
                estudiante INT NOT NULL,
                numero_ticket VARCHAR(50) UNIQUE,
                hora_llegada DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (estudiante) REFERENCES estudiantes(id)
            )
        """)
        logging.info("✅ Base de datos y tablas listas")
        return True
    except Exception as e:
        logging.error(f"❌ Error inicializando DB: {e}")
        return False


def get_db_connection():
    return db




