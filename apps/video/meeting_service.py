"""
Daily.co Video Meeting Service
================================
Daily.co free tier: 2,000 participant-minutes/month
API Docs: https://docs.daily.co/reference

⚠️  FREE PLAN LIMITATIONS:
    - privacy: 'public' only  (private rooms = paid plan)
    - meeting-tokens API = paid plan only
    - Solution: public room + knocking disabled + max 2 participants

Setup:
  1. Sign up at https://www.daily.co/
  2. Go to Developers → API Keys → Copy your key
  3. Add to .env:  DAILY_API_KEY=your_key_here
                   DAILY_DOMAIN=yoursubdomain   (e.g. "myhealthapp" from myhealthapp.daily.co)
"""

import requests
import uuid
from django.conf import settings


DAILY_API_BASE = 'https://api.daily.co/v1'


def _headers():
    return {
        'Authorization': f'Bearer {settings.DAILY_API_KEY}',
        'Content-Type': 'application/json',
    }


def create_meeting_room(appointment_id: int, appointment_dt_str: str) -> dict:
    """
    Creates a Daily.co room for the given appointment.

    FREE PLAN: privacy must be 'public'.
    Room URL is unique/unguessable (UUID in name), so practically private.

    Returns:
        {
            'room_name': 'appt-42-abc123xyz',
            'meeting_link': 'https://yourapp.daily.co/appt-42-abc123xyz',
            'success': True
        }
    or on failure:
        {
            'success': False,
            'error': '...'
        }
    """
    # Unique room name — UUID makes it unguessable even though public
    room_name = f'appt-{appointment_id}-{uuid.uuid4().hex[:12]}'

    payload = {
        'name': room_name,
        'privacy': 'public',           # ✅ FREE plan साठी public लागतं
        'properties': {
            'enable_prejoin_ui': False, # ✅ False — directly join, lobby screen नको
            'enable_chat': True,
            'enable_screenshare': False,
            'max_participants': 2,      # doctor + patient only
            'start_video_off': False,
            'start_audio_off': False,
            'enable_knocking': False,   # knocking UI disable (not needed for 2 people)
            'exp': None,                # no expiry (can set Unix timestamp if needed)
        },
    }

    try:
        resp = requests.post(
            f'{DAILY_API_BASE}/rooms',
            json=payload,
            headers=_headers(),
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        # Daily API returns 'url' directly in response
        meeting_link = data.get('url')
        if not meeting_link:
            domain = getattr(settings, 'DAILY_DOMAIN', '')
            meeting_link = f'https://{domain}.daily.co/{room_name}'
        return {
            'success': True,
            'room_name': room_name,
            'meeting_link': meeting_link,
        }
    except requests.exceptions.RequestException as e:
        return {
            'success': False,
            'error': str(e),
        }


def delete_meeting_room(room_name: str) -> bool:
    """
    Deletes a Daily.co room (called on cancel / reschedule).
    Returns True on success, False on failure.
    """
    if not room_name:
        return True
    try:
        resp = requests.delete(
            f'{DAILY_API_BASE}/rooms/{room_name}',
            headers=_headers(),
            timeout=10,
        )
        return resp.status_code in (200, 204, 404)  # 404 = already deleted, still ok
    except requests.exceptions.RequestException:
        return False


def create_meeting_token(room_name: str, user_name: str, is_owner: bool = False) -> dict:
    """
    ⚠️  Daily.co free plan मध्ये meeting-tokens API available नाही.
    Token शिवाय public room मध्ये join होता येतं — token optional आहे.

    Free plan असल्यामुळे हे function {'success': False, 'token': None} return करतो.
    VideoCallPage.js मध्ये token=None असेल तर URL ने join होतो (public room).
    """
    # Paid plan असेल तर खालील code uncomment करा:
    # payload = {
    #     'properties': {
    #         'room_name': room_name,
    #         'user_name': user_name,
    #         'is_owner': is_owner,
    #         'enable_screenshare': False,
    #     }
    # }
    # try:
    #     resp = requests.post(
    #         f'{DAILY_API_BASE}/meeting-tokens',
    #         json=payload,
    #         headers=_headers(),
    #         timeout=10,
    #     )
    #     resp.raise_for_status()
    #     return {'success': True, 'token': resp.json().get('token')}
    # except requests.exceptions.RequestException as e:
    #     return {'success': False, 'error': str(e)}

    # Free plan: token नाही, public room URL ने join होतो
    return {'success': False, 'token': None}