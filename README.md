# Mi mouse Logitech

Aplicación de escritorio en español para reasignar los botones del **Logitech G502 X PLUS** en **Ubuntu**. Incluye un mapa interactivo, 33 acciones predefinidas y un grabador de combinaciones de teclas. Los cambios se guardan en el perfil activo del mouse a través de `ratbagd`.

![Mapa de los botones del G502 X PLUS](mapa-g502.png)

## Instalar en Ubuntu

1. Abre el [instalador de la versión 1.1.0](dist/mi-mouse-logitech_1.1.0_all.deb) y elige **Download raw file**.
2. Abre una terminal en la carpeta donde descargaste el archivo y ejecuta:

   ```bash
   sudo apt install ./mi-mouse-logitech_1.1.0_all.deb
   ```

3. Busca **Mi mouse Logitech** en el menú de aplicaciones de Ubuntu.

## Comprobar la compatibilidad del mouse

Ejecuta `ratbagctl list`. Si aparece **Logitech G502 X PLUS**, puedes empezar a usar la app.

Si Ubuntu reconoce el mouse como dispositivo de entrada pero `ratbagctl list` solo muestra **Logitech Candy** o no muestra el G502 X PLUS, puede que el paquete de Ubuntu incluya una compilación anterior de libratbag. Descarga el repositorio con **Code → Download ZIP**, descomprímelo y ejecuta desde esa carpeta:

```bash
bash compatibilidad-g502.sh --instalar
```

El script compila una [revisión oficial de libratbag verificada con el receptor 046d:4099](https://github.com/libratbag/libratbag/commit/f9d1574), instala el ejecutable en `/opt/mi-mouse-ratbag` y lo activa mediante systemd. Requiere acceso a Internet y `sudo`. Para volver al servicio de Ubuntu, ejecuta `bash compatibilidad-g502.sh --revertir`. Si el mouse sigue sin aparecer, revisa el registro con `journalctl -u ratbagd.service -n 30 --no-pager`.

## Asignar un botón

Pulsa **Buscar mouse y leer botones**, selecciona un número del dibujo y revisa su acción actual. Elige una acción de la lista y pulsa **Guardar en el mouse**. El botón 0 corresponde al clic izquierdo y está protegido.

Para asignar un atajo propio, pulsa **Grabar combinación…**, presiona el atajo y elige **Usar combinación** antes de guardar. El perfil admite una tecla principal con modificadores. Si GNOME intercepta un atajo global como Alt+Tab, puedes seleccionarlo directamente de la lista.

## Código y empaquetado

Para ejecutar la app desde el código, instala `python3-gi`, `python3-evdev`, `gir1.2-gtk-3.0` y `ratbagd`, y ejecuta `/usr/bin/python3 mi-mouse.py`. Para reconstruir el instalador, ejecuta `bash packaging/build-deb.sh`.

El mapa toma como referencia la [numeración física de Piper para el G502 X PLUS](https://github.com/libratbag/piper/blob/master/data/svgs/logitech-g502-x-plus.svg). Esta herramienta es independiente de Logitech.
