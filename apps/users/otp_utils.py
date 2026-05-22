"""
OTP Utility Functions — Email OTP only
Mobile/SMS OTP काढला आहे.
"""
import random
import string
import logging
from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger(__name__)


def generate_otp(length=6):
    """Generate a random numeric OTP of given length."""
    return ''.join(random.choices(string.digits, k=length))


def send_email_otp(email: str, otp: str, purpose: str = "verification"):
    """
    Email OTP send करतो Gmail SMTP द्वारे.
    """
    subject_map = {
        "registration": "Email Verification OTP - Healthcare Platform",
        "login": "Login OTP - Healthcare Platform",
        "reset": "Password Reset OTP - Healthcare Platform",
    }
    subject = subject_map.get(purpose.lower(), "OTP - Healthcare Platform")

    message = f"""
नमस्कार,

तुमचा OTP: {otp}

हा OTP 10 मिनिटांसाठी valid आहे.

कृपया हा OTP कोणाशी शेअर करू नका.

Healthcare Platform Team
    """.strip()

    html_message = f"""
    <html>
    <body style="font-family: Arial, sans-serif; max-width: 500px; margin: auto; padding: 20px;">
        <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
            <h1 style="color: white; margin: 0;">Healthcare Platform</h1>
        </div>
        <div style="background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e0e0e0;">
            <h2 style="color: #333;">Email Verification</h2>
            <p style="color: #666;">तुमचा One-Time Password (OTP) खाली दिला आहे:</p>
            <div style="background: #fff; border: 2px dashed #764ba2; border-radius: 8px; padding: 20px; text-align: center; margin: 20px 0;">
                <h1 style="color: #764ba2; letter-spacing: 8px; font-size: 36px; margin: 0;">{otp}</h1>
            </div>
            <p style="color: #e74c3c; font-weight: bold;">⏰ हा OTP 10 मिनिटांत expire होईल.</p>
            <p style="color: #999; font-size: 12px;">हा OTP कोणाशी शेअर करू नका. तुम्ही हे request केले नसेल तर ignore करा.</p>
        </div>
    </body>
    </html>
    """

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            html_message=html_message,
            fail_silently=False,
        )
        logger.info(f"Email OTP sent to {email}")
        return True
    except Exception as e:
        logger.error(f"Email OTP send failed to {email}: {str(e)}")
        return False