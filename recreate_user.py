import mysql.connector

conn = mysql.connector.connect(host='localhost', user='root', password='Jinchandra@02', port=3306, database='railway_reservation_db')
cursor = conn.cursor()

try:
    cursor.callproc('RegisterPassenger', ('Avishkar', 20, 'Male', '1234567890', 'avishkar@admin.com', 'ID001', 'avishkar', 'admin123'))
    cursor.execute("UPDATE UserLogin SET Role='Admin' WHERE Username='avishkar'")
    conn.commit()
    print('Created avishkar as Admin!')
except Exception as e:
    print('Error:', e)
finally:
    cursor.close()
    conn.close()
