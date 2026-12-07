temp = str(input("Saisissez une chaîne : "))

integer = 0
character = 0
for char in temp:
    if char.isdigit():
        integer += 1
    else:
        character += 1

print("Lettres :", character)
print("Chiffres :", integer)
