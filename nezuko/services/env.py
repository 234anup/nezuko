from dotenv import load_dotenv, dotenv_values
import nezuko.helpers as nh
import os
import sys

# fix directory issue
sys.path.insert(0, os.getcwd())

ENV_VALUES = {}

if nh.is_unit_testing():
    ENV_VALUES['POSTGRES_HOST'] = os.getenv('POSTGRES_HOST', '127.0.0.1')
    ENV_VALUES['POSTGRES_NAME'] = os.getenv('POSTGRES_NAME', 'nezuko_db')
    ENV_VALUES['POSTGRES_PORT'] = os.getenv('POSTGRES_PORT', '5532')
    ENV_VALUES['POSTGRES_USERNAME'] = os.getenv('POSTGRES_USERNAME', 'nezuko_user')
    ENV_VALUES['POSTGRES_PASSWORD'] = os.getenv('POSTGRES_PASSWORD', 'password')
    ENV_VALUES['REDIS_HOST'] = os.getenv('REDIS_HOST', 'localhost')
    ENV_VALUES['REDIS_PORT'] = os.getenv('REDIS_PORT', '6479')
    ENV_VALUES['REDIS_DB'] = int(os.getenv('REDIS_DB', 0))
    ENV_VALUES['REDIS_PASSWORD'] = os.getenv('REDIS_PASSWORD', '')
    ENV_VALUES['APP_PORT'] = int(os.getenv('APP_PORT', 9900))
    ENV_VALUES['IS_DEV_ENV'] = os.getenv('IS_DEV_ENV', 'TRUE')
    ENV_VALUES['LSP_PORT'] = int(os.getenv('LSP_PORT', 9902))

if nh.is_nezuko_project():
    # load env
    load_dotenv()

    # create and expose ENV_VALUES
    ENV_VALUES = dotenv_values('.env')

    # validation for existence of .env file
    if len(list(ENV_VALUES.keys())) == 0:
        nh.error(
            '.env file is missing from within your local project. '
            'This usually happens when you\'re in the wrong directory. '
            '\n\nIf you haven\'t created a Nezuko project yet, do that by running: \n'
            'nezuko make-project {name}\n'
            'And then go into that project, and run the same command.',
            force_print=True
        )
        os._exit(1)
        nh.terminate_app()
        # raise FileNotFoundError('.env file is missing from within your local project. This usually happens when you\'re in the wrong directory. You can create one by running "cp .env.example .env"')

    if not nh.is_unit_testing() and ENV_VALUES['PASSWORD'] == '':
        raise EnvironmentError('You forgot to set the PASSWORD in your .env file')


def is_dev_env() -> bool:
    return ENV_VALUES.get('IS_DEV_ENV', '').upper() == 'TRUE'
