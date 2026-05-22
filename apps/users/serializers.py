from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth.password_validation import validate_password
from .models import User, UserRole


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Custom JWT serializer that includes user data in token response."""
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['full_name'] = user.full_name
        token['email'] = user.email
        token['role'] = user.role
        token['is_verified'] = user.is_verified
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = {
            'id': self.user.id,
            'full_name': self.user.full_name,
            'email': self.user.email,
            'phone_number': self.user.phone_number,
            'role': self.user.role,
            'is_verified': self.user.is_verified,
        }
        return data


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer for user registration (used after OTP verification)."""
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password]
    )
    password_confirm = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = [
            'full_name', 'email', 'phone_number',
            'role', 'password', 'password_confirm'
        ]
        extra_kwargs = {
            'full_name': {'required': True},
            'email': {'required': True},
        }

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password': 'Passwords do not match.'})
        if attrs.get('role') == UserRole.SUPER_ADMIN:
            raise serializers.ValidationError({'role': 'Cannot register as Super Admin.'})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.is_verified = True
        user.save()
        return user


# ── OTP Serializers (Email only — Phone OTP काढला) ───────────────────────────

class SendOTPSerializer(serializers.Serializer):
    """
    Step 1: Registration साठी OTP पाठवण्यापूर्वी
    email DB मध्ये आधीच आहे का ते check करतो.
    Phone number optional — फक्त save होतो, OTP नाही.
    """
    full_name    = serializers.CharField(required=True)
    email        = serializers.EmailField(required=True)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    role = serializers.ChoiceField(
        choices=[c for c in UserRole.choices if c[0] != UserRole.SUPER_ADMIN],
        required=True
    )
    password         = serializers.CharField(required=True, write_only=True)
    password_confirm = serializers.CharField(required=True, write_only=True)

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                "हे email address आधीच registered आहे. Login करा किंवा वेगळा email वापरा."
            )
        return value.lower()

    def validate_phone_number(self, value):
        if not value:
            return value
        digits_only = ''.join(filter(str.isdigit, value))
        if digits_only and len(digits_only) < 10:
            raise serializers.ValidationError("Valid phone number (किमान 10 digits) द्या.")
        if digits_only and User.objects.filter(phone_number=digits_only).exists():
            raise serializers.ValidationError(
                "हा mobile number आधीच registered आहे."
            )
        return digits_only

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password': 'Passwords जुळत नाहीत.'})
        return attrs


class VerifyEmailOTPSerializer(serializers.Serializer):
    """Step 2: Email OTP verify करतो."""
    email = serializers.EmailField(required=True)
    otp   = serializers.CharField(required=True, min_length=6, max_length=6)


class ResendOTPSerializer(serializers.Serializer):
    """Email OTP resend request."""
    email = serializers.EmailField(required=True)


class CompleteRegistrationSerializer(serializers.Serializer):
    """Step 3: Email OTP verify झाल्यावर account create करतो."""
    email = serializers.EmailField(required=True)


# ── Existing Serializers (unchanged) ─────────────────────────────────────────

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id', 'full_name', 'email', 'phone_number',
            'role', 'is_verified', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'is_verified']


class UpdateProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['full_name', 'phone_number']

    def validate_phone_number(self, value):
        if value and not value.isdigit():
            raise serializers.ValidationError('Phone number must contain only digits.')
        return value


class ChangePasswordSerializer(serializers.Serializer):
    old_password         = serializers.CharField(required=True, write_only=True)
    new_password         = serializers.CharField(
        required=True, write_only=True, validators=[validate_password]
    )
    new_password_confirm = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({'new_password': 'New passwords do not match.'})
        return attrs

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Old password is incorrect.')
        return value