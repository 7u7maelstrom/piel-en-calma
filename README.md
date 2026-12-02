# Piel en Calma

Sitio educativo de cuidado de la piel y solicitud de citas con checkout alojado de Mercado Pago.

## Estado de pagos

El formulario está preparado para crear órdenes de Checkout Pro (Orders API), redirigir al checkout alojado de Mercado Pago y marcar una cita como pagada únicamente después de verificar la orden directamente con la API. El sitio no captura ni almacena números de tarjeta ni CVV.

**Los cobros reales permanecen deshabilitados hasta completar todas las condiciones siguientes:**

- Una persona adulta que sea realmente la titular y responsable del servicio administra la cuenta comercial y sus obligaciones de venta, reembolsos, impuestos y contracargos. Mercado Pago México no permite que una persona menor de edad abra una cuenta para vender. No se debe usar una identidad prestada ni falsear la edad.
- Se ha publicado un aviso de privacidad completo y verdadero.
- `DATABASE_URL` apunta a PostgreSQL persistente y se ha comprobado su disponibilidad y respaldo.
- El servicio utiliza una URL HTTPS pública.
- Los secretos de Mercado Pago y `SECRET_KEY` están configurados en el panel privado del proveedor de alojamiento, nunca en GitHub ni en el navegador.
- Se ha completado y aprobado una prueba de extremo a extremo en modo de prueba antes de activar producción.

El plan gratuito de Render usa un sistema de archivos efímero y Render indica que los servicios gratuitos son para pruebas/proyectos personales, no para aplicaciones de producción. Una base SQLite local no es adecuada para almacenar citas pagadas en ese entorno. Render Free Postgres expira después de 30 días; no debe usarse como almacenamiento permanente para citas reales.

## Características

- Rutinas educativas generales según tipo de piel y objetivo.
- Registro de hábitos local en el navegador.
- Agenda con horarios y bloqueo de citas duplicadas.
- Precio configurado: $350.00 MXN.
- Servicio: Orientación y cuidado de la piel, 30 minutos.
- Checkout alojado de Mercado Pago (Visa/Mastercard sujetos a disponibilidad y aprobación de la cuenta de comercio).
- Webhook firmado y verificación server-side del estado, moneda, referencia e importe.
- SQLite para desarrollo local y PostgreSQL para despliegues persistentes.

## Desarrollo local (sin cobros)

En Arch Linux con Fish:

```fish
cd ~/Descargas/piel-en-calma
python -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python app.py
```

Abre `http://127.0.0.1:5000`. Sin las variables y condiciones de producción, el formulario de pago queda deshabilitado; la página y las guías educativas siguen funcionando.

## Variables de entorno

Configúralas en el panel privado de Render o en un gestor seguro. No publiques los valores ni los envíes por chat.

| Variable | Descripción |
|---|---|
| `MP_MODE` | `test` durante pruebas; `production` únicamente al salir a producción con la persona adulta titular. |
| `MP_ACCESS_TOKEN` | Access Token privado del entorno correspondiente. Debe quedarse solo en el servidor. |
| `MP_WEBHOOK_SECRET` | Clave de firma generada al configurar Webhooks en la aplicación de Mercado Pago. |
| `SECRET_KEY` | Secreto aleatorio del servidor, mínimo 32 caracteres. |
| `PUBLIC_BASE_URL` | URL HTTPS pública exacta, por ejemplo `https://piel-en-calma.onrender.com`. |
| `DATABASE_URL` | Cadena de conexión de PostgreSQL persistente. El esquema debe ser `postgres://` o `postgresql://`. |
| `PERSISTENT_STORAGE_CONFIRMED` | `true` solo después de comprobar que la base de datos es PostgreSQL persistente, con respaldo y acceso desde el servicio. |
| `PRIVACY_NOTICE_READY` | `true` solo después de reemplazar el recordatorio de privacidad de la página por el aviso completo aplicable al responsable real. |
| `CITA_PRECIO_MXN` | Precio del servicio. Valor actual: `350.00`. |
| `APP_TIMEZONE` | `America/Mexico_City`. |
| `CITA_HORARIOS` | Horarios disponibles separados por comas. |

`DATABASE_PATH` solo se utiliza para SQLite durante el desarrollo local. La aplicación no permite iniciar pagos si no detecta PostgreSQL y `PERSISTENT_STORAGE_CONFIRMED=true`.

## Configuración de Webhooks (persona adulta titular)

En la aplicación correspondiente de Mercado Pago, configura la URL HTTPS:

`https://piel-en-calma.onrender.com/webhooks/mercadopago`

Activa el evento de Order/Orders para la integración Checkout Pro vía Orders API y copia la clave secreta del Webhook al entorno privado del servidor como `MP_WEBHOOK_SECRET`. Los nombres exactos del evento se muestran en el panel de integraciones de Mercado Pago. Prueba primero en ambiente de prueba.

La página de retorno del checkout no se toma como prueba de pago. El servidor consulta la orden a Mercado Pago y comprueba referencia externa, moneda e importe; el Webhook también valida la firma antes de consultar la orden.

## Publicación y actualización

1. Reemplaza los archivos del proyecto por esta versión sin borrar el directorio `.git` local.
2. Revisa que `.env` y otros secretos no estén rastreados por Git (`git status --short` y `git ls-files .env`).
3. Ejecuta `git add app.py static/js/app.js requirements.txt .env.example README.md .gitignore` y crea un commit.
4. Sube el commit al repositorio conectado a Render; Render desplegará la nueva versión.
5. Configura primero las variables de prueba y ejecuta pruebas de extremo a extremo con cuentas/tarjetas de prueba autorizadas por Mercado Pago.
6. No habilites cobros reales hasta que la persona adulta responsable haya revisado privacidad, condiciones del servicio, cancelaciones y reembolsos, almacenamiento persistente, impuestos y soporte al cliente.

## Prácticas de seguridad

- Nunca guardes datos de tarjeta o CVV en el sitio.
- Nunca pegues tokens, secretos, códigos de autenticación ni contraseñas en GitHub o en chats.
- No marques una cita como pagada por el parámetro de retorno del navegador.
- La cita solo se marca como pagada tras la consulta server-side a Mercado Pago y la coincidencia de importe, moneda y referencia.
- La orientación de la página es informativa/general y no sustituye diagnóstico, tratamiento ni consulta dermatológica.

## Credenciales de Mercado Pago (entorno de prueba)

Configura los secretos solo en el panel privado de Render (Environment), nunca en GitHub, HTML o JavaScript. Para esta integración server-side con Checkout Pro vía Orders API, el backend usa el **Access Token**; la Public Key no se utiliza en este flujo de redirección a `checkout_url`.

Variables principales:

- `MP_MODE=test`
- `MP_ACCESS_TOKEN`: Access Token copiado desde **Integraciones > Piel en Calma > Prueba > Credenciales**. En esta modalidad de Mercado Pago, el Access Token de prueba también comienza con `APP_USR`; no uses un token de Producción para pruebas.
- `MP_WEBHOOK_SECRET`: firma secreta que Mercado Pago genera en **Configuración de Webhooks** para el entorno Prueba.
- `PUBLIC_BASE_URL=https://piel-en-calma.onrender.com`
- `CITA_PRECIO_MXN=350.00`
- `SECRET_KEY`: valor aleatorio de al menos 32 caracteres.
- `DATABASE_URL`: conexión PostgreSQL persistente.
- `PRIVACY_NOTICE_READY=true` solo cuando el aviso completo esté publicado.
- `PERSISTENT_STORAGE_CONFIRMED=true` solo después de verificar la conexión y persistencia de PostgreSQL.

En Mercado Pago > Configuración de Webhooks, selecciona **Prueba**, configura la URL `https://piel-en-calma.onrender.com/webhooks/mercadopago`, activa el evento **Order (Mercado Pago)** y guarda. Copia la firma secreta resultante a `MP_WEBHOOK_SECRET` dentro de Render.

La ruta `/webhooks/mercadopago` valida `x-signature` y `x-request-id`; después consulta la Order a Mercado Pago y solo marca una cita como pagada cuando coinciden la referencia, el importe, la moneda y el estado acreditado.

**No habilites Producción** hasta completar pruebas, aviso de privacidad, base de datos de larga duración y revisión operativa. El dueño adulto responsable de la actividad comercial debe administrar la cuenta comercial y sus credenciales.
