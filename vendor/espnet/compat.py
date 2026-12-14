def strtobool(value):
    value = str(value).lower()
    if value in ("y","yes","t","true","on","1"):
        return True
    if value in ("n","no","f","false","off","0"):
        return False
    raise ValueError(value)
