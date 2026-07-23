import mysql.connector

conn = mysql.connector.connect(host='localhost', user='root', password='Jinchandra@02', port=3306, database='railway_reservation_db')
cursor = conn.cursor()

try:
    cursor.execute('INSERT IGNORE INTO UserLogin (Username, Password, Role) VALUES ("demo_user", "demo", "Passenger")')
    cursor.execute('INSERT IGNORE INTO Passenger (PassengerName, Age, Gender, MobileNumber, Email, IdentityProofNumber, Username) VALUES ("Demo Pass", 25, "Male", "9999999999", "demo@demo.com", "ID999", "demo_user")')
    
    # Mumbai to New Delhi (Rajdhani)
    cursor.execute('INSERT IGNORE INTO Train (TrainName, TrainNumber, SourceStation, DestinationStation, DepartureTime, ArrivalTime, TotalSeats) VALUES ("Rajdhani Express", "12951", "Mumbai", "New Delhi", "17:00:00", "08:30:00", 1296)')
    
    # Mumbai to Kerala (Netravati)
    cursor.execute('INSERT IGNORE INTO Train (TrainName, TrainNumber, SourceStation, DestinationStation, DepartureTime, ArrivalTime, TotalSeats) VALUES ("Netravati Express", "16345", "Mumbai", "Thiruvananthapuram", "11:40:00", "18:00:00", 1296)')
    
    # Vande Bharat (Mumbai to Gandhinagar)
    cursor.execute('INSERT IGNORE INTO Train (TrainName, TrainNumber, SourceStation, DestinationStation, DepartureTime, ArrivalTime, TotalSeats) VALUES ("Vande Bharat Express", "20901", "Mumbai", "Gandhinagar", "06:00:00", "12:25:00", 1296)')

    # Shatabdi Express (Mumbai to Pune)
    cursor.execute('INSERT IGNORE INTO Train (TrainName, TrainNumber, SourceStation, DestinationStation, DepartureTime, ArrivalTime, TotalSeats) VALUES ("Shatabdi Express", "12025", "Mumbai", "Pune", "06:45:00", "09:55:00", 1296)')

    # Tejas Express (Mumbai to Karmali)
    cursor.execute('INSERT IGNORE INTO Train (TrainName, TrainNumber, SourceStation, DestinationStation, DepartureTime, ArrivalTime, TotalSeats) VALUES ("Tejas Express", "22119", "Mumbai", "Madgaon", "05:50:00", "14:40:00", 1296)')

    conn.commit()

    # Get IDs
    cursor.execute("SELECT TrainID FROM Train WHERE TrainNumber='12951'")
    t1 = cursor.fetchone()[0]
    
    cursor.execute("SELECT TrainID FROM Train WHERE TrainNumber='16345'")
    t2 = cursor.fetchone()[0]
    
    cursor.execute("SELECT PassengerID FROM Passenger WHERE Username='demo_user'")
    p_id = cursor.fetchone()[0]

    # Trains are initialized, but all seats are left 100% vacant as per user request.
    print('Demo setup completed successfully! Trains are completely vacant.')
except Exception as e:
    print('Error:', e)
finally:
    cursor.close()
    conn.close()
