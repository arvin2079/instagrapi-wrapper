import os, threading
from instagrapi import Client
from instagrapi.mixins.challenge import ChallengeChoice
from instagrapi.exceptions import RateLimitError, ChallengeRequired, LoginRequired

from constants import (
    MEDIA_DIR,
    ARCHIVE_DIR,
    SESSIONS_DIR,
    AGENT_ACCOUNTS,
)


def operate_safely(func):
    def wrapper(*args, **kwargs):
        try:
            func(*args, **kwargs)
        except ChallengeRequired as e:
            print("challenge required: ", e)
        except RateLimitError as e:
            print("rate limit error: ", e)
        except LoginRequired as e:
            print("login required")

    return wrapper


class InstagramAgentWrapper:
    def __init__(self, username, password, thread_id=None):
        self.cl = Client()
        self.username = username
        self.password = password
        self.thread_id = thread_id
        self.session_file = os.path.join(SESSIONS_DIR, username + ".json")
        self.cl.delay_range = [1, 3]
        self.cl.challenge_code_handler = self.challenge_code_handler
        self.authenticate_user()

    ## sample challenge resolver method with IMAP
    ## https://subzeroid.github.io/instagrapi/usage-guide/challenge_resolver.html
    def challenge_code_handler(username, choice):
        if choice == ChallengeChoice.SMS:
            # return get_code_from_sms(username)
            pass
        elif choice == ChallengeChoice.EMAIL:
            # return get_code_from_email(username)
            pass
        return False

    @operate_safely
    def authenticate_user(self):
        if os.path.exists(self.session_file):
            self.cl.load_settings(self.session_file)
            print(f"Loaded session from {self.session_file}.")
            try:
                self.cl.login(self.username, self.password)
                self.cl.get_timeline_feed()
                print("Session is valid and login successful using saved session.")
            except LoginRequired:
                print("Saved session was invalid. Need to perform a fresh login.")
                try:
                    self.cl.set_settings({})
                    self.cl.login(self.username, self.password)
                    self.cl.dump_settings(self.session_file)
                    print("Fresh login successful, new session saved.")
                except Exception as e_relogin:
                    print(f"Fresh login failed after invalid session: {e_relogin}")
            except Exception as e_session_use:
                print(
                    f"Error while using saved session: {e_session_use}. Trying fresh login."
                )
                try:
                    self.cl.login(self.username, self.password)
                    self.cl.dump_settings(self.session_file)
                    print(
                        "Fresh login successful after session error, new session saved."
                    )
                except Exception as e_fresh_fallback:
                    print(f"Fresh login fallback also failed: {e_fresh_fallback}")

        else:
            print("No session file found. Performing fresh login...")
            try:
                self.cl.login(self.username, self.password)
                self.cl.dump_settings(self.session_file)
                print(f"Fresh login successful, session saved to {self.session_file}.")
            except Exception as e_initial_login:
                print(f"Initial fresh login failed: {e_initial_login}")

        if self.cl.user_id:
            print(f"Successfully authenticated. User ID: {self.cl.user_id}")
        else:
            print(
                "Authentication failed. Check credentials and previous error messages."
            )

    @operate_safely
    def download_unread_videos_from_thread(self, wait_till_finish=False):
        """
        Downloads unread video and reel messages from a given direct thread without blocking main execution.
        """

        def worker():
            os.makedirs(MEDIA_DIR + "_" + self.username, exist_ok=True)

            if not self.thread_id:
                print("❌ No thread_id found!")
                return

            # Fetch the thread and its messages
            thread = self.cl.direct_thread(self.thread_id, 10)
            last_read_message_id = list(thread.last_seen_at.values())[-1].item_id

            for message in thread.messages:
                message = message.model_dump()

                if message["id"] == last_read_message_id:
                    break

                try:
                    media_type = message["clip"]["media_type"]
                    if media_type != 2:
                        continue
                except (TypeError, KeyError):
                    continue

                try:
                    media_code = message["clip"]["code"]
                    media_pk = self.cl.media_pk_from_code(media_code)

                    print("📥 Downloading video (%s)..." % self.username)
                    path = self.cl.video_download(
                        media_pk, folder=MEDIA_DIR + "_" + self.username
                    )
                    print("✅ Downloaded to", path)
                except Exception as e:
                    print("❌", e)
                    continue

            self.cl.direct_send_seen(self.thread_id)

        if wait_till_finish:
            worker()
        else:
            threading.Thread(target=worker).start()

    @operate_safely
    def upload_video_from_media(self, delete=False, wait_till_finish=False):
        def move_to_archive(file_path):
            """
            Moves a file to the archive directory using only the os module.

            Parameters:
                file_path (str): Path to the file to be moved.
            """
            if not os.path.isfile(file_path):
                print(f"❌ File does not exist: {file_path}")
                return

            # Create archive directory if it doesn't exist
            os.makedirs(ARCHIVE_DIR + "_" + self.username, exist_ok=True)

            # Get the filename and target path
            filename = os.path.basename(file_path)
            target_path = os.path.join(ARCHIVE_DIR + "_" + self.username, filename)

            try:
                os.rename(file_path, target_path)
                print(f"✅ Moved to archive: {target_path}")
            except Exception as e:
                print(f"❌ Failed to move: {e}")

        def worker():
            # Get absolute path to current directory
            current_dir = os.getcwd()

            # Construct the full path
            target_path = os.path.join(current_dir, MEDIA_DIR + "_" + self.username)

            # List all file paths inside target_path
            file_paths = []
            for root, dirs, files in os.walk(target_path):
                for file in files:
                    if file.lower().endswith(".mp4"):
                        abs_file_path = os.path.abspath(os.path.join(root, file))
                        file_paths.append(abs_file_path)

            if len(file_paths) > 0:
                print("uploading for (%s)..." % self.username)
                self.cl.clip_upload(file_paths[0], "بفرست براش")
                print("uploaded")

                if delete:
                    os.remove(file_paths[0])
                    os.remove(file_paths[0] + ".jpg")
                else:
                    move_to_archive(file_paths[0])
                    os.remove(file_paths[0] + ".jpg")
            else:
                print("No video file exists to be uploaded!")

        if wait_till_finish:
            worker()
        else:
            threading.Thread(target=worker).start()

    def find_thread_id(self, sender_username: str) -> str | None:
        """
        Find the Direct Message thread ID with the given sender's username.

        Parameters:
            sender_username (str): Instagram username of the message sender.

        Returns:
            str | None: The thread ID if found, else None.
        """
        inbox = self.cl.direct_threads()

        for thread in inbox:
            users = thread.users
            usernames = [user.username.lower() for user in users]

            if sender_username.lower() in usernames:
                return thread.id

        return None
