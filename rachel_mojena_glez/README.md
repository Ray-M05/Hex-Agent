# Estrategia del jugador HEX

La estrategia implementada para el jugador se basa en **búsqueda adversarial Minimax con poda alpha-beta**.

## Descripción

En cada turno, el jugador analiza un conjunto de movimientos candidatos y evalúa sus consecuencias mediante una búsqueda Minimax limitada en profundidad. La poda alpha-beta permite descartar ramas que no pueden mejorar la decisión final, reduciendo el costo computacional.

## Componentes principales

### 1. Profundidad adaptativa
La profundidad de búsqueda no es fija. Se ajusta dinámicamente según:
- el tamaño del tablero,
- la cantidad de casillas vacías,
- la fase de la partida.

En aperturas se usa menor profundidad para ahorrar tiempo, mientras que en etapas medias y finales se profundiza más para tomar decisiones más precisas.

### 2. Selección heurística de movimientos candidatos
Para evitar explorar todas las casillas vacías del tablero, el algoritmo genera solo movimientos prometedores:
- si el tablero está vacío, prioriza el centro;
- en otro caso, considera casillas vacías cercanas a fichas ya colocadas;
- luego ordena los candidatos según una heurística rápida.

Esta heurística favorece:
- conectar fichas propias,
- bloquear conexiones del rival,
- ocupar posiciones cercanas al centro.

### 3. Función de evaluación
Cuando la búsqueda alcanza el límite de profundidad, el estado del tablero se evalúa con una heurística compuesta de conexión y soporte estructural.

La evaluación calcula una distancia mínima de conexión para cada jugador:
- una celda propia tiene costo 0,
- una celda vacía tiene costo 1,
- una celda rival se considera bloqueada.

Con esto se estima cuántos pasos faltan para completar el camino ganador. El valor base favorece los estados donde mi conexión está más avanzada que la del oponente.

Además, se mide cuántas casillas vacías tienen al menos dos vecinos propios, ya que esas posiciones suelen servir para consolidar cadenas, reforzar conexiones locales y crear puntos de unión útiles en jugadas futuras.

De esta manera, la evaluación no solo considera qué tan cerca está cada jugador de conectar sus bordes, sino también qué tan sólida y prometedora es su estructura en el tablero.

### 4. Detección táctica inmediata
Antes de lanzar la búsqueda completa, el jugador revisa:
- si puede ganar en una sola jugada;
- si el rival puede ganar en una sola jugada y conviene bloquearlo.

Esto mejora la respuesta táctica y evita perder oportunidades simples.

### 5. Control de tiempo y robustez
El jugador usa un presupuesto de tiempo por jugada inferior a 5 segundos. Si el tiempo se agota o ocurre algún problema durante la búsqueda, se devuelve una jugada válida de respaldo para evitar descalificación.

## Resumen de la estrategia
En conjunto, el jugador combina:
- búsqueda Minimax con poda alpha-beta,
- profundidad adaptativa,
- selección heurística de candidatos,
- evaluación basada en distancia de conexión y soporte estructural,
- detección táctica inmediata,
- control estricto del tiempo.

Esto permite obtener un jugador competitivo, con buen balance entre calidad de decisión y eficiencia computacional.