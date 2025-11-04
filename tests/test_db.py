from app import get_db_connection

def test_insert_pet():
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("INSERT INTO petowner (name, email, contact) VALUES (%s, %s, %s)", ("Alex", "alex@gmail.com", "077645367"))
    db.commit()

    cursor.execute("SELECT * FROM petowner WHERE name = %s", ("Alex",))
    result = cursor.fetchone()
    assert result is not None

