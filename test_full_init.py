import mysql.connector
from mysql.connector import pooling

try:
    # 1. Create database if not exists
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='root',
        port=3306,
        charset='utf8'
    )
    cursor = conn.cursor()
    cursor.execute("CREATE DATABASE IF NOT EXISTS smart_attendance_db")
    conn.commit()
    cursor.close()
    conn.close()
    print("Database check/creation successful!")

    # 2. Try pool without pool_reset_mode
    pool = mysql.connector.pooling.MySQLConnectionPool(
        pool_name="attendance_pool",
        pool_size=5,
        host='localhost',
        user='root',
        password='root',
        database='smart_attendance_db',
        port=3306,
        charset='utf8'
    )
    print("Pool initialization successful!")
    
    conn2 = pool.get_connection()
    print("Successfully retrieved connection from pool!")
    conn2.close()
    print("Connection closed back to pool.")
except Exception as e:
    print(f"ERROR: {e}")
