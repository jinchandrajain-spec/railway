import mysql.connector

conn = mysql.connector.connect(host='localhost', user='root', password='Jinchandra@02', port=3306, database='railway_reservation_db')
cursor = conn.cursor()

try:
    cursor.execute("INSERT IGNORE INTO UserLogin (Username, Password, Role) VALUES ('admin', 'admin', 'Admin')")
    conn.commit()
    print('Created admin/admin user!')
except Exception as e:
    print('Error:', e)
finally:
    cursor.close()
    conn.close()
