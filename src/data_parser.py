import json

def get_user_name(user_data):
    """
    Extracts the username from the provided user profile database or API response.
    """
    if isinstance(user_data, str):
        user_data = json.loads(user_data)
    return user_data["name"]