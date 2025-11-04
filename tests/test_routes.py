
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app

def test_home_route():
    app.testing = True 
    tester = app.test_client()
    response = tester.get('/')
    assert response.status_code == 200

def test_login_route():
    tester = app.test_client()
    response = tester.get('/login')
    assert response.status_code == 200

def test_register_route():
    tester = app.test_client()
    response = tester.get('/register')
    assert response.status_code in [200, 302] 

def test_owner_dashboard_route():
    tester = app.test_client()
    response = tester.get('/petowner/home')
    assert response.status_code in [200, 302] 

def test_vet_dashboard_route():
    tester = app.test_client()
    response = tester.get('/veterinarian/home')
    assert response.status_code in [200, 302]

def test_staff_dashboard_route():
    tester = app.test_client()
    response = tester.get('/staff/home')
    assert response.status_code in [200, 302]

def test_logout_route():
    tester = app.test_client()
    response = tester.get('/logout')
    assert response.status_code == 302  





