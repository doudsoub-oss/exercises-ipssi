# TP 1 · Les bases

Un fichier par exercice : `ex01_fibonacci.py`, `ex02_divisibles.py`, etc.

## Exercice 1 · Fibonacci

Affichez la suite de Fibonacci jusqu'à 50 (exclu). Chaque nombre est la somme des deux précédents : 0, 1, 1, 2, 3, 5, 8…

```
1
1
2
3
5
8
13
21
34
```

## Exercice 2 · Divisibles

Affichez, séparés par des virgules, les nombres entre 1500 et 2700 (inclus) divisibles par 7 et multiples de 5.

```
1505,1540,1575,1610,1645,…,2625,2660,2695
```

## Exercice 3 · Pairs et impairs

Comptez les nombres pairs et impairs de `nombres = (1, 2, 3, 4, 5, 6, 7, 8, 9)`.

```
Nombre de nombres pairs : 4
Nombre de nombres impairs : 5
```

## Exercice 4 · FizzBuzz

Affichez les entiers de 1 à 50. Pour les multiples de 3, affichez `Fizz` ; pour les multiples de 5, `Buzz` ; pour les multiples de 3 et de 5, `FizzBuzz`.

```
1
2
Fizz
4
Buzz
…
14
FizzBuzz
…
49
Buzz
```

## Exercice 5 · Médiane

Demandez trois nombres à l'utilisateur et affichez leur médiane.

```
Premier nombre : 25
Deuxième nombre : 15
Troisième nombre : 35
Médiane des trois nombres :
25
```

## Exercice 6 · Températures

Convertissez une température saisie en Celsius vers Fahrenheit, ou l'inverse. La dernière lettre indique l'unité.

```
Température à convertir (ex. 45F, 102C) : 104F
La température en Celsius est de 40 degrés.
```

Formules : `F = C × 9 / 5 + 32` et `C = (F − 32) × 5 / 9`.

## Exercice 7 · Lettres et chiffres

Demandez une chaîne et comptez ses lettres et ses chiffres.

```
Saisissez une chaîne : IPSSI2024
Lettres 5
Chiffres 4
```

## Exercice 8 · Tous différents

Écrivez une fonction `tous_differents(nombres)` qui renvoie `True` si tous les nombres de la liste sont différents.

```python
print(tous_differents([1, 5, 7, 9]))
print(tous_differents([2, 4, 5, 5, 7, 9]))
```

```
True
False
```
