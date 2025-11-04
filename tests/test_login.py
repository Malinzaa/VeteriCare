from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.service import Service
import time

service = Service("C:/Users/Malinsa/geckodriver.exe")
options = webdriver.FirefoxOptions()
options.set_preference("signon.rememberSignons", False) 
options.set_preference("signon.autofillForms", False)

driver = webdriver.Firefox(service=service, options=options)

try:
    driver.get("http://localhost:5000/login")
    time.sleep(3)

    email_input = driver.find_element(By.NAME, "email")
    password_input = driver.find_element(By.NAME, "password")
    email_input.clear()
    password_input.clear()

    email_input.send_keys("mono.malinsa@gmail.com")
    password_input.send_keys("jinjin")

    time.sleep(5)
    driver.find_element(By.TAG_NAME, "button").click()

    time.sleep(5)  # Wait to observe dashboard after login

finally:
    driver.quit()

