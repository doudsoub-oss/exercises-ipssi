temp = str(input("Température à convertir (ex. 45F, 102C) : "))

if temp[-1] in ['F', 'f']:
    res = (float(temp[:-1]) - 32) * 5 / 9
    print("Température en Celsius : ", res)
elif temp[-1] in ['C', 'c']:
    res = float(temp[:-1]) * 9 / 5 + 32
    print("Température en Fahrenheit : ", res)
else:
    print("Format de température inconnu.")
