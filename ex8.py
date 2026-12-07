def tous_differents(list: list):
    x, y = len(list), len(list)
    for i in range(x):
        for j in range(i + 1, y):
            if list[i] == list[j]:
                return False
    return True


print(tous_differents([1, 5, 7, 9]))
print(tous_differents([2, 4, 5, 5, 7, 9]))
