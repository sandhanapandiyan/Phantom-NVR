from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from database import DatabaseManager

class User(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash

    @staticmethod
    def get(user_id):
        db = DatabaseManager()
        user_data = db.get_user_by_id(user_id)
        if user_data:
            return User(user_data['id'], user_data['username'], user_data['password'])
        return None

    @staticmethod
    def get_by_username(username):
        db = DatabaseManager()
        user_data = db.get_user_by_username(username)
        if user_data:
            return User(user_data['id'], user_data['username'], user_data['password'])
        return None

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
