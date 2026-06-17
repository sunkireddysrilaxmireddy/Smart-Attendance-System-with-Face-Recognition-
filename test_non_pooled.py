import mysql.connector

try:
    # Connect
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='root',
        database='smart_attendance_db',
        port=3306,
        charset='utf8'
    )
    print("SUCCESS: Connected!")
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT 1 as val")
    res = cursor.fetchall()
    print(f"Result: {res}")
    cursor.close()
    conn.close()
    print("SUCCESS: Closed connection successfully!")
except Exception as e:
    print(f"FAILED: {e}")
