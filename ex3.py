odd = 0
even = 0
for i in range(9):
    if i % 2 != 0:
        odd += 1
    else:
        even += 1

print("Nombre de nombres impairs : ", odd)
print("Nombre de nombres pairs : ", even)
