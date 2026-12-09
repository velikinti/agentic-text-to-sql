from db.orm.user_session_table import UserSession
from datetime import datetime, timezone
from db_connection import db_session


# Get session by access token
def get_session_by_access_token(username: str, access_token: str) -> UserSession:
    try:
        with db_session() as session:
            session.execute("SELECT * FROM user_session WHERE username = %s AND access_token = %s", (username, access_token))
            print(f"Fetching session for access token: {access_token}")
            session_info = session.fetchone()
            if not session_info:
                print(f"No session found for access token: {access_token}")
                return None
            return UserSession(username=session_info['username'], access_token=session_info['access_token'], refresh_token=session_info['refresh_token'], expired_at=session_info['expired_at'])
    except Exception as e:
        print(f"Error fetching session: {e}")
        raise e

# Get session by refresh token hash
def get_session_by_refresh_token_hash(refresh_token_hash: str) -> UserSession:
    try:
        with db_session() as session:
            session.execute("SELECT * FROM user_session WHERE refresh_token = %s", (refresh_token_hash,))
            print(f"Fetching session for refresh token hash: {refresh_token_hash}")
            session_info = session.fetchone()
            if not session_info:
                print(f"No session found for refresh token hash: {refresh_token_hash}")
                return None
            return UserSession(username=session_info['username'], access_token=session_info['access_token'], refresh_token=session_info['refresh_token'], expired_at=session_info['expired_at'])
    except Exception as e:
        print(f"Error fetching session: {e}")
        raise e

# Create session for a user
def create_session(username: str, access_token: str, refresh_token: str, expired_at: datetime):
    try:
        with db_session() as session:
            session.execute("Select * from user_session where username = %s", (username,))
            session_info = session.fetchone()
            if session_info:
                raise ValueError("Session already exists for this user.")
            new_session = UserSession(username=username, access_token=access_token, refresh_token=refresh_token, expired_at=expired_at)
            session.execute("INSERT INTO user_session (username, access_token, refresh_token, created_at, updated_at, expired_at) VALUES (%s, %s, %s, %s, %s, %s)",
                            (new_session.username, new_session.access_token, new_session.refresh_token, datetime.now(timezone.utc), datetime.now(timezone.utc), new_session.expired_at))
            session.connection.commit()
            return new_session
    except Exception as e:
        print(f"Error creating session: {e}")
        raise e

# Update session
def update_session(username: str, access_token: str, refresh_token: str, updated_at: datetime, expired_at: datetime):
    try:
        with db_session() as session:
            session.execute("Select * from user_session where username = %s", (username,))
            session_info = session.fetchone()
            print(f"session_info : {session_info}")
            if not session_info:
                print(f"No session found for username: {username}")
                raise ValueError("Session not found.")
            
            session.execute("UPDATE user_session SET access_token = %s, refresh_token = %s, updated_at = %s, expired_at = %s WHERE username = %s",
                            (access_token, refresh_token, updated_at, expired_at, username))
            session.connection.commit()
            user_session = UserSession(username=username, access_token=access_token, refresh_token=refresh_token, expired_at=expired_at)
            return user_session
    except Exception as e:
        print(f"Error fetching session: {e}")
        raise e

# Delete session
def delete_session(username: str, access_token: str):
    try:
        with db_session() as session:
            session.execute("DELETE FROM user_session WHERE username = %s AND access_token = %s", (username, access_token))
            session.connection.commit()
    except Exception as e:
        print(f"Error deleting session: {e}")
        raise e