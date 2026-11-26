
import requests

# Backend API URLs
BASE_URL = "http://127.0.0.1:8000"

LOGIN_URL = BASE_URL + "/api/auth/login"
TEACHER_URL = BASE_URL + "/api/teachers"


# STEP 1: Login as Admin
login_data = {
    "username": "admin",
    "password": "admin123"
}

login_response = requests.post(
    LOGIN_URL,
    json=login_data
)

print("Login status:", login_response.status_code)

# Stop if login fails
if login_response.status_code != 200:
    print("Admin login failed!")
    print(login_response.text)
    raise SystemExit

# STEP 2: Extract access token
login_result = login_response.json()

token = login_result["access_token"]

print("Admin login successful!")


# STEP 3: Prepare authorization headers
headers = {
    "Authorization": f"Bearer {token}"
}


# STEP 4: Enter new teacher details
teacher_data = {
    "name": "Rahul Sharma",
    "email": "rahul@gmail.com",
    "phone": "9876543210",
    "subject": "Mathematics",
    "username": "rahul.teacher",
    "password": "Rahul@123"
}


# STEP 5: Send teacher information to backend
teacher_response = requests.post(
    TEACHER_URL,
    json=teacher_data,
    headers=headers
)


# STEP 6: Display result
print("Teacher creation status:", teacher_response.status_code)

try:
    print("Server response:", teacher_response.json())
except ValueError:
    print("Server response:", teacher_response.text)
