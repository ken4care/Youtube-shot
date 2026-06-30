from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
import time

# ========================= CONFIG =========================
VIDEO_FILE = 'short.mp4'
TOKEN_FILE = 'token.json'

TITLE = 'Your Short Title'
DESCRIPTION = 'Description here\n\n#shorts #yourtag #moretags'
TAGS = ['shorts', 'yourtag', 'example']
CATEGORY_ID = '24'          # 24 = Entertainment (common for Shorts)
PRIVACY = 'public'          # 'public', 'private', or 'unlisted'
# SCHEDULED_TIME = '2026-07-15T15:30:00Z'   # Uncomment for scheduling

# =========================================================

def main():
    # Load credentials
    creds = Credentials.from_authorized_user_file(TOKEN_FILE)
    
    youtube = build('youtube', 'v3', credentials=creds)

    body = {
        'snippet': {
            'title': TITLE,
            'description': DESCRIPTION,
            'tags': TAGS,
            'categoryId': CATEGORY_ID
        },
        'status': {
            'privacyStatus': PRIVACY,
            # 'publishAt': SCHEDULED_TIME,   # Only works with private/unlisted first
            'selfDeclaredMadeForKids': False,   # Important for Shorts
        }
    }

    media = MediaFileUpload(
        VIDEO_FILE,
        chunksize=-1,      # upload in one chunk (good for small Shorts)
        resumable=True
    )

    request = youtube.videos().insert(
        part='snippet,status',
        body=body,
        media_body=media
    )

    print("Uploading Short...")
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploaded {int(status.progress() * 100)}%")

    print("✅ Upload successful!")
    print(f"Video ID: {response['id']}")
    print(f"Watch it here: https://youtu.be/{response['id']}")

if __name__ == '__main__':
    main()