# MVC Data Visualization (Observer pattern)

Distributed MVC app: one Model, three Views (sheet, pie, bar), two Controllers (C1, C2).
Python 3 standard library only. No installation needed.

## Run on one laptop
python model.py
python view.py sheet
python view.py pie
python view.py bar
python c1.py
python c2.py

Open http://localhost:9001, 9002, 9003 (Views) and 9101, 9102 (Controllers).

## Run on two laptops
Laptop A (Model + Controllers):
python model.py
python c1.py http://IP_A:8000
python c2.py http://IP_A:8000

Laptop B (Views):
python view.py sheet http://IP_A:8000 IP_B
python view.py pie http://IP_A:8000 IP_B
python view.py bar http://IP_A:8000 IP_B

Ports: Model 8000, Views 9001-9003, C1 9101, C2 9102.
Allow these ports in the firewall.