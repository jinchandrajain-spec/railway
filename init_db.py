import mysql.connector

conn = mysql.connector.connect(host='localhost', user='root', password='Jinchandra@02', port=3306)
cursor = conn.cursor()

# 1. Drop and Recreate DB
cursor.execute("DROP DATABASE IF EXISTS railway_reservation_db")
cursor.execute("CREATE DATABASE railway_reservation_db")
cursor.execute("USE railway_reservation_db")

# 2. Create Tables
tables = [
    """CREATE TABLE UserLogin (
        Username VARCHAR(50) PRIMARY KEY,
        Password VARCHAR(100) NOT NULL,
        Role VARCHAR(20) NOT NULL
    )""",
    """CREATE TABLE Passenger (
        PassengerID INT AUTO_INCREMENT PRIMARY KEY,
        PassengerName VARCHAR(100) NOT NULL,
        Age INT NOT NULL,
        Gender VARCHAR(10) NOT NULL,
        MobileNumber VARCHAR(15) UNIQUE NOT NULL,
        Email VARCHAR(100) UNIQUE NOT NULL,
        IdentityProofNumber VARCHAR(50) UNIQUE NOT NULL,
        Username VARCHAR(50) NOT NULL,
        FOREIGN KEY (Username) REFERENCES UserLogin(Username)
    )""",
    """CREATE TABLE Train (
        TrainID INT AUTO_INCREMENT PRIMARY KEY,
        TrainName VARCHAR(100) NOT NULL,
        TrainNumber VARCHAR(20) UNIQUE NOT NULL,
        SourceStation VARCHAR(50) NOT NULL,
        DestinationStation VARCHAR(50) NOT NULL,
        DepartureTime TIME NOT NULL,
        ArrivalTime TIME NOT NULL,
        TotalSeats INT NOT NULL
    )""",
    """CREATE TABLE Reservation (
        ReservationID INT AUTO_INCREMENT PRIMARY KEY,
        PassengerID INT NOT NULL,
        TrainID INT NOT NULL,
        JourneyDate DATE NOT NULL,
        BoardingStation VARCHAR(50) NOT NULL,
        DropOffStation VARCHAR(50) NOT NULL,
        CoachType VARCHAR(20) NOT NULL,
        SeatNumber INT NOT NULL,
        ReservationStatus VARCHAR(20) NOT NULL,
        BerthPreference VARCHAR(20) NOT NULL,
        MealOption VARCHAR(20) NOT NULL,
        BlockedUntil DATETIME,
        FOREIGN KEY (PassengerID) REFERENCES Passenger(PassengerID),
        FOREIGN KEY (TrainID) REFERENCES Train(TrainID)
    )""",
    """CREATE TABLE Ticket (
        TicketID INT AUTO_INCREMENT PRIMARY KEY,
        ReservationID INT NOT NULL,
        FareAmount DECIMAL(10,2) NOT NULL,
        BookingDate DATE NOT NULL,
        PaymentStatus VARCHAR(20) NOT NULL,
        FOREIGN KEY (ReservationID) REFERENCES Reservation(ReservationID)
    )"""
]

for t in tables:
    cursor.execute(t)

# 3. Create Procedures, Functions, Triggers
routines = [
    """CREATE FUNCTION CheckSeatAvailability(p_train_id INT, p_journey_date DATE) RETURNS INT DETERMINISTIC
    BEGIN
        DECLARE v_total_seats INT;
        DECLARE v_booked_seats INT;
        DECLARE v_available_seats INT;
        
        SELECT TotalSeats INTO v_total_seats FROM Train WHERE TrainID = p_train_id;
        SELECT COUNT(*) INTO v_booked_seats FROM Reservation 
        WHERE TrainID = p_train_id AND JourneyDate = p_journey_date 
        AND (ReservationStatus = 'Confirmed' OR (ReservationStatus = 'Blocked' AND BlockedUntil > NOW()));
        
        SET v_available_seats = v_total_seats - v_booked_seats;
        IF v_available_seats < 0 THEN
            SET v_available_seats = 0;
        END IF;
        
        RETURN v_available_seats;
    END""",
    """CREATE FUNCTION CalculateFare(p_train_id INT, p_boarding VARCHAR(50), p_dropoff VARCHAR(50), p_coach_type VARCHAR(20), p_meal_opt VARCHAR(20)) RETURNS DECIMAL(10,2) DETERMINISTIC
    BEGIN
        DECLARE v_dist DECIMAL(10,2);
        DECLARE v_base_fare DECIMAL(10,2);
        DECLARE v_multiplier DECIMAL(4,2);
        DECLARE v_final_fare DECIMAL(10,2);
        
        IF p_boarding = 'Mumbai' AND p_dropoff = 'New Delhi' THEN SET v_dist = 1384.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Kota' THEN SET v_dist = 920.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Vadodara' THEN SET v_dist = 362.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Surat' THEN SET v_dist = 233.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Thiruvananthapuram' THEN SET v_dist = 1500.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Kozhikode' THEN SET v_dist = 980.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Mangaluru' THEN SET v_dist = 740.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Madgaon' THEN SET v_dist = 430.0;
        ELSEIF p_boarding = 'Mumbai' AND p_dropoff = 'Ratnagiri' THEN SET v_dist = 330.0;
        ELSE SET v_dist = 500.0;
        END IF;
        
        SET v_base_fare = v_dist * 1.5;
        
        IF p_coach_type = 'Sleeper' THEN SET v_multiplier = 1.0;
        ELSEIF p_coach_type = '3AC' THEN SET v_multiplier = 1.5;
        ELSEIF p_coach_type = '2AC' THEN SET v_multiplier = 2.0;
        ELSEIF p_coach_type = 'Chair Car' THEN SET v_multiplier = 1.5;
        ELSEIF p_coach_type = 'Exec Chair Car' THEN SET v_multiplier = 2.5;
        ELSEIF p_coach_type = 'Tatkal' THEN SET v_multiplier = 2.5;
        ELSE SET v_multiplier = 1.0;
        END IF;
        
        SET v_final_fare = v_base_fare * v_multiplier;
        
        IF p_meal_opt = 'Veg' THEN SET v_final_fare = v_final_fare + 150.00;
        ELSEIF p_meal_opt = 'Non-Veg' THEN SET v_final_fare = v_final_fare + 250.00;
        END IF;
        
        RETURN v_final_fare;
    END""",
    """CREATE TRIGGER Before_Reservation_Insert
    BEFORE INSERT ON Reservation
    FOR EACH ROW
    BEGIN
        DECLARE v_avail_seats INT;
        DECLARE v_max_seat INT;
        DECLARE v_min_bound INT;
        DECLARE v_max_bound INT;
        
        SET v_avail_seats = CheckSeatAvailability(NEW.TrainID, NEW.JourneyDate);
        
        IF v_avail_seats > 0 THEN
            IF NEW.CoachType = 'Sleeper' THEN
                SET v_min_bound = 1; SET v_max_bound = 720;
            ELSEIF NEW.CoachType = '3AC' THEN
                SET v_min_bound = 721; SET v_max_bound = 1080;
            ELSEIF NEW.CoachType = '2AC' THEN
                SET v_min_bound = 1081; SET v_max_bound = 1296;
            ELSEIF NEW.CoachType = 'Exec Chair Car' THEN
                SET v_min_bound = 1; SET v_max_bound = 140;
            ELSEIF NEW.CoachType = 'Chair Car' THEN
                SET v_min_bound = 141; SET v_max_bound = 1296;
            ELSE
                SET v_min_bound = 1; SET v_max_bound = 1296;
            END IF;
            
            SELECT COALESCE(MAX(SeatNumber), v_min_bound - 1) INTO v_max_seat 
            FROM Reservation 
            WHERE TrainID = NEW.TrainID AND JourneyDate = NEW.JourneyDate AND CoachType = NEW.CoachType AND ReservationStatus IN ('Confirmed', 'Blocked');
            
            IF v_max_seat < v_max_bound THEN
                SET NEW.SeatNumber = v_max_seat + 1;
            ELSE
                SET NEW.SeatNumber = 0;
            END IF;
            
            IF NEW.SeatNumber > 0 THEN
                IF NEW.ReservationStatus != 'Blocked' THEN
                    SET NEW.ReservationStatus = 'Confirmed';
                END IF;
            ELSE
                SET NEW.ReservationStatus = 'Waiting';
            END IF;
        ELSE
            SET NEW.SeatNumber = 0;
            SET NEW.ReservationStatus = 'Waiting';
        END IF;
    END""",
    """CREATE TRIGGER After_Reservation_Insert
    AFTER INSERT ON Reservation
    FOR EACH ROW
    BEGIN
        DECLARE v_fare DECIMAL(10,2);
        SET v_fare = CalculateFare(NEW.TrainID, NEW.BoardingStation, NEW.DropOffStation, NEW.CoachType, NEW.MealOption);
        INSERT INTO Ticket (ReservationID, FareAmount, BookingDate, PaymentStatus) VALUES (NEW.ReservationID, v_fare, CURDATE(), 'Paid');
    END""",
    """CREATE PROCEDURE RegisterPassenger(
        IN p_name VARCHAR(100),
        IN p_age INT,
        IN p_gender VARCHAR(10),
        IN p_mobile VARCHAR(15),
        IN p_email VARCHAR(100),
        IN p_id_proof VARCHAR(50),
        IN p_username VARCHAR(50),
        IN p_password VARCHAR(100)
    )
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            RESIGNAL;
        END;
        
        INSERT INTO UserLogin (Username, Password, Role) VALUES (p_username, p_password, 'Passenger');
        INSERT INTO Passenger (PassengerName, Age, Gender, MobileNumber, Email, IdentityProofNumber, Username) 
        VALUES (p_name, p_age, p_gender, p_mobile, p_email, p_id_proof, p_username);
    END""",
    """CREATE PROCEDURE AddTrain(
        IN p_name VARCHAR(100),
        IN p_number VARCHAR(20),
        IN p_source VARCHAR(50),
        IN p_dest VARCHAR(50),
        IN p_dept_time TIME,
        IN p_arr_time TIME,
        IN p_seats INT
    )
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            RESIGNAL;
        END;
        
        INSERT INTO Train (TrainName, TrainNumber, SourceStation, DestinationStation, DepartureTime, ArrivalTime, TotalSeats)
        VALUES (p_name, p_number, p_source, p_dest, p_dept_time, p_arr_time, p_seats);
    END""",
    """CREATE PROCEDURE BookTicket(
        IN p_passenger_id INT,
        IN p_train_id INT,
        IN p_journey_date DATE,
        IN p_boarding VARCHAR(50),
        IN p_dropoff VARCHAR(50),
        IN p_coach_type VARCHAR(20),
        IN p_berth_pref VARCHAR(20),
        IN p_meal_opt VARCHAR(20),
        OUT p_new_res_id INT,
        OUT p_status_msg VARCHAR(100)
    )
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            SET p_new_res_id = -1;
            SET p_status_msg = 'Error occurred during booking';
        END;
        
        INSERT INTO Reservation (PassengerID, TrainID, JourneyDate, BoardingStation, DropOffStation, CoachType, SeatNumber, ReservationStatus, BerthPreference, MealOption)
        VALUES (p_passenger_id, p_train_id, p_journey_date, p_boarding, p_dropoff, p_coach_type, 0, 'Pending', p_berth_pref, p_meal_opt);
        
        SET p_new_res_id = LAST_INSERT_ID();
        
        SELECT ReservationStatus INTO p_status_msg FROM Reservation WHERE ReservationID = p_new_res_id;
    END""",
    """CREATE PROCEDURE BlockSeat(
        IN p_passenger_id INT,
        IN p_train_id INT,
        IN p_journey_date DATE,
        IN p_boarding VARCHAR(50),
        IN p_dropoff VARCHAR(50),
        IN p_coach_type VARCHAR(20),
        OUT p_new_res_id INT,
        OUT p_status_msg VARCHAR(100)
    )
    BEGIN
        DECLARE v_avail INT;
        
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            SET p_new_res_id = -1;
            SET p_status_msg = 'Error occurred during blocking';
        END;
        
        SET v_avail = CheckSeatAvailability(p_train_id, p_journey_date);
        IF v_avail > 0 THEN
            INSERT INTO Reservation (PassengerID, TrainID, JourneyDate, BoardingStation, DropOffStation, CoachType, SeatNumber, ReservationStatus, BerthPreference, MealOption, BlockedUntil)
            VALUES (p_passenger_id, p_train_id, p_journey_date, p_boarding, p_dropoff, p_coach_type, 0, 'Blocked', 'No Preference', 'No Meal', DATE_ADD(NOW(), INTERVAL 5 MINUTE));
            
            SET p_new_res_id = LAST_INSERT_ID();
            SET p_status_msg = 'Blocked';
        ELSE
            SET p_new_res_id = -1;
            SET p_status_msg = 'No seats available';
        END IF;
    END""",
    """CREATE PROCEDURE FinalizeBooking(
        IN p_res_id INT,
        IN p_berth_pref VARCHAR(20),
        IN p_meal_opt VARCHAR(20),
        OUT p_status_msg VARCHAR(100)
    )
    BEGIN
        DECLARE v_status VARCHAR(20);
        DECLARE v_blocked_until DATETIME;
        
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            SET p_status_msg = 'Error occurred during finalization';
        END;
        
        SELECT ReservationStatus, BlockedUntil INTO v_status, v_blocked_until 
        FROM Reservation WHERE ReservationID = p_res_id;
        
        IF v_status = 'Blocked' AND v_blocked_until > NOW() THEN
            UPDATE Reservation 
            SET ReservationStatus = 'Confirmed', BerthPreference = p_berth_pref, MealOption = p_meal_opt 
            WHERE ReservationID = p_res_id;
            
            SET p_status_msg = 'Confirmed';
        ELSE
            SET p_status_msg = 'Block Expired';
            UPDATE Reservation SET ReservationStatus = 'Cancelled' WHERE ReservationID = p_res_id;
        END IF;
    END""",
    """CREATE PROCEDURE CancelTicket(
        IN p_reservation_id INT
    )
    BEGIN
        DECLARE v_train_id INT;
        DECLARE v_journey_date DATE;
        DECLARE v_seat_number INT;
        DECLARE v_waiting_res_id INT;
        DECLARE v_status VARCHAR(20);
        
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            RESIGNAL;
        END;
        
        SELECT TrainID, JourneyDate, SeatNumber, ReservationStatus INTO v_train_id, v_journey_date, v_seat_number, v_status 
        FROM Reservation WHERE ReservationID = p_reservation_id;
        
        IF v_status = 'Confirmed' OR v_status = 'Waiting' THEN
            UPDATE Reservation SET ReservationStatus = 'Cancelled', SeatNumber = 0 WHERE ReservationID = p_reservation_id;
            UPDATE Ticket SET PaymentStatus = 'Refunded' WHERE ReservationID = p_reservation_id;
            
            IF v_status = 'Confirmed' THEN
                SELECT ReservationID INTO v_waiting_res_id 
                FROM Reservation 
                WHERE TrainID = v_train_id AND JourneyDate = v_journey_date AND ReservationStatus = 'Waiting' 
                ORDER BY ReservationID ASC LIMIT 1;
                
                IF v_waiting_res_id IS NOT NULL THEN
                    UPDATE Reservation SET ReservationStatus = 'Confirmed', SeatNumber = v_seat_number WHERE ReservationID = v_waiting_res_id;
                END IF;
            END IF;
        END IF;
    END""",
    """CREATE PROCEDURE GetPassengerManifest(
        IN p_train_id INT,
        IN p_journey_date DATE
    )
    BEGIN
        DECLARE v_done INT DEFAULT FALSE;
        DECLARE v_passenger_name VARCHAR(100);
        DECLARE v_age INT;
        DECLARE v_gender VARCHAR(10);
        DECLARE v_seat_number INT;
        DECLARE v_coach_type VARCHAR(20);
        
        DECLARE manifest_cursor CURSOR FOR 
            SELECT p.PassengerName, p.Age, p.Gender, r.SeatNumber, r.CoachType 
            FROM Reservation r 
            JOIN Passenger p ON r.PassengerID = p.PassengerID 
            WHERE r.TrainID = p_train_id AND r.JourneyDate = p_journey_date AND r.ReservationStatus = 'Confirmed'
            ORDER BY r.SeatNumber;
            
        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = TRUE;
        
        DROP TEMPORARY TABLE IF EXISTS TempManifest;
        CREATE TEMPORARY TABLE TempManifest (
            PassengerName VARCHAR(100),
            Age INT,
            Gender VARCHAR(10),
            SeatNumber INT,
            CoachType VARCHAR(20)
        );
        
        OPEN manifest_cursor;
        
        read_loop: LOOP
            FETCH manifest_cursor INTO v_passenger_name, v_age, v_gender, v_seat_number, v_coach_type;
            IF v_done THEN
                LEAVE read_loop;
            END IF;
            INSERT INTO TempManifest VALUES (v_passenger_name, v_age, v_gender, v_seat_number, v_coach_type);
        END LOOP;
        
        CLOSE manifest_cursor;
        
        SELECT * FROM TempManifest;
        DROP TEMPORARY TABLE TempManifest;
    END"""
]

for r in routines:
    cursor.execute(r)

conn.commit()
print("Database Schema Re-initialized Successfully!")
cursor.close()
conn.close()
