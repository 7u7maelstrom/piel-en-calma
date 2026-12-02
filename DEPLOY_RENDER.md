# Publicar Piel en Calma gratis en Render

Este proyecto es una aplicación Flask, por lo que debe publicarse como **Web Service**, no como Static Site.

## 1. Subir el código a GitHub

1. Crea un repositorio nuevo, preferentemente privado, llamado `piel-en-calma`.
2. Sube el contenido de esta carpeta (incluidos `app.py`, `requirements.txt`, `render.yaml`, `templates/` y `static/`).
3. No subas `.env`, `.venv/`, `instance/`, ni archivos de base de datos. El `.gitignore` ya excluye estos elementos.
4. `.env.example` no contiene credenciales y puede permanecer en el repositorio.

Desde una terminal Fish abierta en esta carpeta, después de crear el repositorio en GitHub, puedes ejecutar:

```fish
 git init
 git add .
 git commit -m "Publicar Piel en Calma"
 git branch -M main
 git remote add origin https://github.com/USUARIO/piel-en-calma.git
 git push -u origin main
```

Sustituye `USUARIO` por tu usuario de GitHub. Si Git avisa que el repositorio ya está inicializado o que `origin` ya existe, no repitas esos pasos sin revisar `git remote -v`.

## 2. Crear el servicio gratuito en Render

1. Entra a https://render.com/ y conecta GitHub.
2. En el panel de Render selecciona **New + > Web Service**.
3. Selecciona el repositorio `piel-en-calma`.
4. Configura:
   - Runtime: `Python 3`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
   - Instance Type: `Free`
   - Health Check Path: `/health`
5. Crea el servicio y espera a que termine el despliegue.

Render dará una dirección del tipo `https://nombre-del-servicio.onrender.com`.

## 3. Variables de entorno sugeridas

En Render > servicio > Environment, agrega:

```text
CITA_PRECIO_MXN=350.00
APP_TIMEZONE=America/Mexico_City
```

También genera una clave de sesión en tu computadora con:

```fish
python -c 'import secrets; print(secrets.token_hex(32))'
```

Copia el resultado como variable `SECRET_KEY` en Render. No la publiques en GitHub ni la envíes por chat.

No configures credenciales reales de Mercado Pago todavía. Sin un aviso de privacidad completo y una base de datos persistente, la aplicación debe permanecer como presentación pública y el botón de pago seguirá desactivado.

## 4. Comprobar la publicación

Abre la URL que Render asignó. Después abre `https://TU-SERVICIO.onrender.com/health`; debe responder `{"status":"ok"}`.

## Límites importantes del plan gratuito

- Render suspende el servicio gratuito después de 15 minutos sin tráfico; la primera visita posterior puede tardar cerca de un minuto en despertar.
- El sistema de archivos del servicio gratuito es efímero. Los archivos SQLite locales pueden perderse cuando se suspende, reinicia o vuelve a desplegar el servicio.
- Por ello, **no aceptes citas reales ni cobros reales usando la SQLite local de este despliegue**. Primero hay que migrar la agenda a una base de datos persistente y completar/revisar el aviso de privacidad.
- Los recursos gratuitos son apropiados para una demostración o proyecto personal, no para una operación comercial que necesite disponibilidad y almacenamiento garantizados.
