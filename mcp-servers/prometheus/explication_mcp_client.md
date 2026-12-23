# Communication entre le MCP Client et le MCP Server

Ces deux imports permettent à notre **MCP Client** de communiquer avec
le **MCP Server**. On va les comprendre séparément.

``` python
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
```

## 1. `ClientSession`

``` python
from mcp import ClientSession
```

C'est une classe du SDK MCP qui permet de gérer la communication entre
le client et le serveur.

Elle permet notamment de :

-   Initialiser la communication avec `session.initialize()`.
-   Récupérer les outils avec `session.list_tools()`.
-   Appeler un outil avec `session.call_tool()`.

Exemple dans notre projet :

``` python
async with ClientSession(read, write) as session:
    await session.initialize()
    result = await session.call_tool("get_cpu_usage")
```

**En résumé :** `ClientSession` = gérer les échanges avec le serveur
MCP.

## 2. `StdioServerParameters`

``` python
from mcp import StdioServerParameters
```

Cette classe permet de définir les informations nécessaires pour
démarrer le serveur MCP.

Dans notre code :

``` python
server_params = StdioServerParameters(
    command=sys.executable,
    args=["mcp-servers/prometheus/server.py"]
)
```

-   `command` : quel programme exécuter (ici Python).
-   `args` : quel fichier exécuter (notre serveur Prometheus).

**En résumé :** `StdioServerParameters` = définir comment démarrer le
serveur.

## 3. `stdio_client`

``` python
from mcp.client.stdio import stdio_client
```

C'est une fonction qui établit la connexion avec le serveur MCP en
utilisant deux flux :

-   `stdin` : envoyer les messages au serveur.
-   `stdout` : recevoir les messages du serveur.

Dans notre code :

``` python
async with stdio_client(server_params) as (read, write):
```

-   `read` : recevoir les réponses.
-   `write` : envoyer les demandes.

**En résumé :** `stdio_client` = établir le canal de communication.

## 4. Comment les trois travaillent ensemble ?

1.  **`StdioServerParameters`** : définit comment démarrer le serveur.
2.  **`stdio_client`** : établit la communication.
3.  **`ClientSession`** : gère les échanges et les appels aux outils.

### Une analogie simple

Imagine que tu téléphones à quelqu'un :

-   `StdioServerParameters` : connaître le numéro à appeler.
-   `stdio_client` : établir l'appel.
-   `ClientSession` : discuter et échanger des informations.

## À retenir pour ton entretien

Nous utilisons le SDK MCP Python. `StdioServerParameters` configure le
lancement du serveur, `stdio_client` établit la communication via
`stdin`/`stdout` et `ClientSession` permet d'interagir avec les outils
exposés par le serveur.
