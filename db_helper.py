import mysql.connector
from mysql.connector import pooling
import logging
from config import Config

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def init_db_pool():
    try:
        # First, try to connect without specifying database to ensure it exists
        conn = mysql.connector.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            port=Config.DB_PORT,
            charset=Config.DB_CHARSET
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.DB_NAME}")
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("Database initialization successful (database created/verified).")
    except mysql.connector.Error as err:
        logger.error(f"Error initializing database: {err}")
        raise err

def get_connection():
    return mysql.connector.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        port=Config.DB_PORT,
        charset=Config.DB_CHARSET
    )

def execute_query(query, params=None, commit=False):
    """Execute a single query and return the cursor or rowcount."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query, params or ())
        if commit:
            conn.commit()
            result = cursor.lastrowid if cursor.lastrowid else cursor.rowcount
        else:
            result = cursor.fetchall()
        return result
    except mysql.connector.Error as err:
        logger.error(f"Query execution failed: {err} | Query: {query}")
        raise err
    finally:
        cursor.close()
        conn.close()

def init_db_schema(schema_file_path):
    """Reads schema file and initializes tables, then inserts default accounts."""
    try:
        # Connect to run database setup
        conn = mysql.connector.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            port=Config.DB_PORT,
            charset=Config.DB_CHARSET
        )
        cursor = conn.cursor()
        
        with open(schema_file_path, 'r', encoding='utf-8') as f:
            schema_sql = f.read()
            
        # Clean comments from SQL content to prevent skipping valid statements
        cleaned_statements = []
        statements = schema_sql.split(';')
        for statement in statements:
            lines = statement.split('\n')
            cleaned_lines = [line for line in lines if not line.strip().startswith('--')]
            stmt = '\n'.join(cleaned_lines).strip()
            if stmt:
                cleaned_statements.append(stmt)

        for stmt in cleaned_statements:
            cursor.execute(stmt)
                
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("Database schema initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize database schema: {e}")
        raise e

def seed_default_users():
    """Legacy helper kept for compatibility; accounts are created via sign up."""
    pass
