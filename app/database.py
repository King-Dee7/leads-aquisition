from supabase import create_client, Client
import os
from dotenv import load_dotenv

load_dotenv()

db: Client = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_KEY"],
)
