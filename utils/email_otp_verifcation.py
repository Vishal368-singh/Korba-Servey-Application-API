
from random import random


def generate_otp():
    """Generate a 6-digit OTP."""
    return str(random.randint(100000, 999999))

def send_otp_email(email: str, otp: str):
    """Send the OTP to the user's email address."""
    print(f"Sending OTP {otp} to email: {email}")