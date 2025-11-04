from app import app

def test_vet_calendar_data():
    tester = app.test_client()
    with tester.session_transaction() as sess:
        sess['user_id'] = 8
        sess['role'] = 'veterinarian'
    
    response = tester.get('/veterinarian/calendar-data')
    assert response.status_code == 200
    assert isinstance(response.get_json(), list)

def test_owner_calendar_data():
    tester = app.test_client()
    with tester.session_transaction() as sess:
        sess['user_id'] = 4
        sess['role'] = 'petowner'
    
    response = tester.get('/petowner/calendar-data')
    assert response.status_code == 200
    assert isinstance(response.get_json(), list)

def test_staff_calendar_data():
    tester = app.test_client()
    response = tester.get('/staff/calendar-data')
    
    assert response.status_code == 200
    
    data = response.get_json()
    assert isinstance(data, list)
    
    if data: 
        event = data[0]
        assert 'title' in event
        assert 'start' in event
        assert 'id' in event
    
