import hashlib,json,secrets
if __name__=='__main__':
    keys={}
    for role in ('admin','analyst'):
        key=secrets.token_urlsafe(32);print(f'{role} API key: {key}');keys[hashlib.sha256(key.encode()).hexdigest()]={'tenant':'demo','actor':role,'role':role,'purposes':['analytics','email','advertising']}
    print('AUDIENCE_KEYS='+repr(json.dumps(keys,separators=(',',':'))))
