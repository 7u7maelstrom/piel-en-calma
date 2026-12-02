# Piel en Calma

Sitio educativo y adaptable a móviles para el cuidado básico de la piel, exfoliación responsable, manchas, cicatrices y estrías. Incluye un módulo de solicitud de citas con pagos alojados por Mercado Pago Checkout Pro.

## Tecnologías

- **HTML5 y CSS3**: estructura, diseño adaptable y modo claro/oscuro.
- **JavaScript**: navegación, rutinas, registro de hábitos, disponibilidad de horarios y redirección al checkout.
- **Python + Flask**: servidor, API de rutinas, agenda, creación de órdenes y retorno de pago.
- **SQLite**: almacenamiento local de solicitudes de cita para desarrollo.
- **Mercado Pago Checkout Pro (Orders API)**: procesa el pago fuera del sitio. El formulario de Piel en Calma nunca recibe datos de tarjeta ni CVV.

## Ejecutar en Arch Linux / Fish

Desde la carpeta del proyecto:

```fish
python -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
./.venv/bin/python app.py
```

Abre `http://127.0.0.1:5000`. No es obligatorio activar el entorno virtual; invocar `./.venv/bin/python` evita el problema de `activate` de Bash al usar Fish.

## Configuración de pagos

El módulo queda desactivado hasta completar el precio y credenciales del proveedor. Edita `.env` en tu computadora o define variables de entorno en el servicio de alojamiento. No subas `.env` a GitHub y no compartas las claves en chats, capturas, frontend ni repositorios.

Variables necesarias:

```dotenv
MP_MODE=test
MP_ACCESS_TOKEN=TEST-...tu_token_de_prueba...
MP_WEBHOOK_SECRET=...firma_secreta_del_webhook...
PRIVACY_NOTICE_READY=false
PERSISTENT_STORAGE_CONFIRMED=false
CITA_PRECIO_MXN=350.00
# Servicio: Orientación y cuidado de la piel · Duración: 30 minutos
PUBLIC_BASE_URL=http://127.0.0.1:5000
APP_TIMEZONE=America/Mexico_City
CITA_HORARIOS=09:00,10:00,11:00,12:00,13:00,15:00,16:00,17:00
DATABASE_PATH=instance/bookings.sqlite3
```

- `CITA_PRECIO_MXN`: precio configurado de $350.00 MXN para esta cita. La aplicación usa ese mismo importe al mostrar el servicio y crear la orden de pago.
- `MP_MODE=test`: solo acepta un Access Token de prueba que empiece por `TEST-`.
- `MP_MODE=production`: solo acepta un Access Token de producción que empiece por `APP_USR-`, y requiere `PUBLIC_BASE_URL` con HTTPS, firma Webhook, aviso de privacidad listo y almacenamiento persistente confirmado. Si falta alguna condición, el formulario de cobro permanece desactivado.
- `MP_WEBHOOK_SECRET`: firma secreta de Webhooks, necesaria para verificar notificaciones de órdenes.
- `PRIVACY_NOTICE_READY=true`: solo después de sustituir el marcador de la página por un aviso de privacidad completo y revisado.
- `PERSISTENT_STORAGE_CONFIRMED=true`: solo después de configurar `DATABASE_PATH` para apuntar a almacenamiento persistente.
- `PUBLIC_BASE_URL`: dirección base usada para volver al sitio después del checkout.
- `CITA_HORARIOS`: horarios separados por comas en formato `HH:MM`.

**Cuenta de pagos y edad:** la cuenta comercial, sus credenciales, el cobro real y cualquier cambio a producción deben ser administrados por la persona adulta titular del negocio o su representante autorizado. La casilla de confirmación del formulario exige que la reservación/pago la realice una persona adulta o su madre, padre o tutor. No compartas aquí claves ni datos bancarios.

### Flujo integrado

1. La persona agenda el servicio “Orientación y cuidado de la piel” (30 minutos), elige fecha y horario disponible, y aporta nombre y correo.
2. El servidor valida el horario y crea una solicitud pendiente.
3. Flask crea una orden en `POST https://api.mercadopago.com/v1/orders` y redirige a `checkout_url`.
4. El pago se introduce exclusivamente en Mercado Pago Checkout Pro.
5. Al volver al sitio, Flask consulta la orden en la API. Los Webhooks también se validan con la firma del proveedor y consultan el estado directamente.
6. La reserva solo se marca como `paid` cuando la orden está acreditada; el parámetro de retorno del navegador no confirma un pago por sí mismo.

Mercado Pago Checkout Pro en México publica soporte para tarjetas Visa y Mastercard (crédito y débito), sujeto a la configuración y habilitación de la cuenta comercial. La integración utiliza Orders API, que la documentación actual recomienda para integraciones nuevas.

## Webhook en producción

Una vez que exista una dirección pública HTTPS:

1. Configura en la aplicación de Mercado Pago el evento **Order (Mercado Pago)**.
2. Usa como URL de notificación: `https://TU-DOMINIO/webhooks/mercadopago`.
3. Copia la firma secreta que genera Mercado Pago en `MP_WEBHOOK_SECRET` en las variables privadas del alojamiento.
4. Envía una notificación simulada desde el panel y revisa la respuesta HTTP 200.

La ruta verifica la firma con el validador oficial de Mercado Pago y consulta `GET /v1/orders/{order_id}` antes de cambiar el estado de una cita.

## Importante antes de aceptar citas reales

- El aviso de privacidad que aparece en la página es un **marcador pendiente**, no un aviso legal completo. El responsable debe reemplazarlo con su aviso válido antes de recopilar datos reales.
- SQLite sirve para desarrollo local. Los sistemas de alojamiento gratuito pueden borrar o no conservar archivos locales; antes de aceptar citas reales en Internet, conecta una base de datos persistente (por ejemplo, PostgreSQL administrado) y adapta `DATABASE_PATH`/la capa de datos.
- Configura políticas reales de cancelación, reembolso, horarios y contacto del servicio. La muestra no sustituye una agenda comercial completa ni manda correos de confirmación.
- No se recopila información médica; la cita está descrita como orientación cosmética y no sustituye valoración dermatológica.
- Prueba todo en modo test antes de cualquier activación de producción.

## Publicar con Render

1. Sube el proyecto a GitHub sin `.env`, `.venv`, `instance/` ni archivos de base de datos.
2. En Render crea un Web Service desde el repositorio.
3. Build command: `pip install -r requirements.txt`.
4. Start command: `gunicorn app:app`.
5. Configura las variables de entorno de prueba en el panel del servicio.
6. Para Webhooks y operación real, usa HTTPS y una base de datos persistente; no uses SQLite local como almacenamiento definitivo en un alojamiento con disco efímero.

## Estructura

```text
piel-en-calma/
├── app.py
├── requirements.txt
├── Procfile
├── Dockerfile
├── render.yaml
├── .env.example
├── README.md
├── templates/
│   ├── index.html
│   └── payment_result.html
└── static/
    ├── css/styles.css
    └── js/
        ├── app.js
        └── payment-result.js
```
