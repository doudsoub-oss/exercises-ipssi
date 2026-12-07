a = float(input("Premier nombre : "))
b = float(input("Deuxième nombre : "))
c = float(input("Troisième nombre : "))

mediane = sorted([a, b, c])[1]

print("Médiane des trois nombres :")
print(int(mediane) if mediane.is_integer() else mediane)
