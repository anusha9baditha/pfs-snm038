from itsdangerous import URLSafeTimedSerializer
secret_key='code$345'
def endata(data):
    obj=URLSafeTimedSerializer(secret_key)
    return obj.dumps(data,salt='email verify')
def dndata(data):
    obj=URLSafeTimedSerializer(secret_key)
    return obj.loads(data,salt='email verify',max_age=180)