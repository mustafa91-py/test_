import os
os.environ["LOCALFORGE_SKIP_BOOTSTRAP"]="1"

from db_manager import init_db
init_db()
