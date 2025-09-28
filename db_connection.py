import mysql.connector

def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Niramay@2004",  # Change this to your MySQL root password
        database="clinicwell_db"
    )