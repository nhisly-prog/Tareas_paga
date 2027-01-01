# Tareas_paga

Tareas de los niños para conseguir la paga mensual

Tareas de casa, puntos del mes y ahorros. La página va en GitHub Pages y los datos se guardan en una hoja de Google tuya.

## 1. La hoja de datos (desde un ordenador)

1. Crea una hoja nueva en https://sheets.new y ponle nombre.
2. Abre **Extensiones > Apps Script**. Borra lo que haya, pega todo `Code.gs` (te lo pasó Claude en el chat) y guarda.
3. Elige la función `instalar` arriba y pulsa **Ejecutar**. Google pedirá permiso. Si avisa de que la app no está verificada, entra en **Configuración avanzada** y continúa: el código es este mismo y solo accede a esta hoja.
4. En la hoja habrá pestañas nuevas. En **Personas**, cambia "Hijo 1" e "Hijo 2" por los nombres, uno por fila.
5. En Apps Script, pulsa **Implementar > Nueva implementación > Aplicación web**. Ejecutar como: **Yo**. Quién tiene acceso: **Cualquier usuario**.
6. Copia la dirección que termina en `/exec`.

## 2. La página en GitHub

1. Crea un repositorio y sube `index.html`.
2. En **Settings > Pages**, elige **Deploy from a branch**, rama `main`, carpeta `/ (root)`.
3. En un par de minutos tendrás la dirección de la página.

## 3. Conectar a la familia

1. Abre la página, pulsa **Conectar con la familia** y pega la dirección `/exec` y el código familiar (está en la pestaña **Ajustes**).
2. Pulsa **Copiar enlace familiar** y envíalo a cada uno. Solo tienen que abrirlo una vez en cada dispositivo.

## Cambiar cosas

- Tareas y puntos: pestaña **Tareas**. Deja "Otras" con ese nombre para que pida escribir qué es.
- Objetivo y paga: pestaña **Ajustes**. Las pagas ya sumadas no cambian de importe.
- No cambies el nombre de una persona después de empezar: su historial va unido a él.
- Si cambias `Code.gs`, publica una versión nueva en **Implementar > Gestionar implementaciones**.

## Atletismo

`actualizar_marcas.py` busca las actas de la Federació Catalana y guarda en `marcas.json` solo las marcas de la familia, desde la temporada 2022. GitHub lo ejecuta cada lunes y miércoles. Para lanzarlo a mano: **Actions > Actualizar marcas de atletismo > Run workflow**.

Los nombres completos van cifrados en el script. Cada niño se reconoce por el nombre de pila de la pestaña **Personas**. Si usa un apodo, la página le pedirá su nombre completo una vez en cada dispositivo.

En `marcas.json`, el apartado `revisar` apunta las actas en las que salen pero no se ha entendido la marca.

## Privacidad

No subas al repositorio el enlace familiar, el código ni la dirección `/exec`. Quien tenga el enlace puede ver y apuntar datos. Si se escapa, cambia el código en **Ajustes** y vuelve a compartir el enlace.
