# Mourão Tech — Otimizador de PC e Jogos

> **Criado por Diego Mourão**
> **Repositório:** <https://github.com/diegoleres/mourao-tech> · **Download (Windows):** <https://github.com/diegoleres/mourao-tech/releases/latest>

Programa desktop para **diagnosticar, otimizar e limpar qualquer PC gamer com Windows 10/11**, com foco em
**todos os jogos instalados** — e, de bônus, um preset gráfico automático para quem joga FiveM / GTA RP.

Feito em Python puro (somente biblioteca padrão: `tkinter`, `winreg`, `ctypes`, `xml.etree`), sem dependências
externas, com **backup automático restaurável** antes de qualquer alteração e **execução sempre como administrador**.

---

## Como abrir

- Duplo clique em **`Iniciar Mourão Tech.cmd`** → pede permissão de administrador (UAC) e abre o programa, ou
- **`dist\Mourão Tech.exe`** (executável único, manifesto `requireAdministrator` + versão/ícone embutidos), ou
- No terminal, dentro da pasta `mourao-tech`:

```bat
python -m mourao_tech
```

O programa **sempre roda como administrador**: o launcher `.cmd` eleva via UAC, o `.exe` já pede UAC pelo
manifesto e `python -m mourao_tech` tenta se reabrir elevado (se o UAC for recusado, avisa e fecha). O modo de
diagnóstico `--diag`/`--json`/`--html` é somente leitura e roda sem elevar. Instância única: abrir duas vezes
mostra "O Mourão Tech já está aberto".

Requisitos: Windows 10/11 com Python 3.10+ (testado em 3.13). O `tkinter` já vem com o instalador oficial do Python.

### Gerar o executável (.exe) e o instalador

```bat
build_exe.cmd        :: gera dist\Mourão Tech.exe (onefile, windowed, --uac-admin, versão/ícone)
```

Instalador opcional: compile `installer\mourao_tech.iss` no Inno Setup 6 após o build.
**Observação:** o `.exe` não é assinado digitalmente — em outros PCs o SmartScreen pode exibir "Windows protegeu
seu PC". Para distribuir em escala, assine o binário com um certificado de código.

### Modo linha de comando

```bat
python -m mourao_tech --diag              :: relatório completo no terminal
python -m mourao_tech --json              :: diagnóstico bruto em JSON (para integrações)
python -m mourao_tech --html [arquivo]    :: gera relatório HTML (padrão: MourãoTech_relatorio.html)
python -m mourao_tech --version
```

Atalhos na interface: **F5** reanalisa; **Ctrl+1…6** trocam de aba.

---

## O que o programa faz

### 1. Painel (diagnóstico)
- **Pontuação do PC (0–100)** por categoria, com **histórico**: mostra a variação desde a última análise
  (`%LOCALAPPDATA%\MouraoTech\history.json`).
- **Alertas priorizados** (Crítico / Alto / Médio / Info / OK) com explicação e atalho para corrigir.
- **Relatórios**: Exportar HTML, Exportar TXT e Copiar diagnóstico (com todos os dados coletados).
- Detecta automaticamente:
  - CPU, GPU (VRAM real via registro) e **dados ao vivo da GPU NVIDIA** via `nvidia-smi` (temperatura, uso, clock, consumo);
  - **RAM por slot** (canal único vs dual channel, XMP/DOCP), **monitor** (Hz atual vs máximo), **discos** (SSD/HD por letra)
    e **espaço livre** (alerta de disco quase cheio);
  - **Todos os jogos instalados** com launcher, pasta, disco, tamanho e executável principal;
  - Plano de energia, Modo Jogo, GameDVR, HAGS, FSO, preferência de GPU, ajustes de CPU, **overlays em execução**
    (Medal, Overwolf, RTSS, Game Bar, NVIDIA Overlay), **teste rápido de rede** (ping/jitter/perda ICMP) e
    **Windows 10 sem suporte**;
  - **Itens de limpeza** disponíveis (tamanho e quantidade por categoria).

### 2. Otimizações (aplicar com 1 clique, tudo com backup)
| Item | O que faz |
|---|---|
| **Preset FiveM (Equilibrado ou Máximo FPS)** *(bônus, aparece se o FiveM existir)* | Reescreve o `gta5_settings.xml`: sombras, reflexos, SSAO, PostFX, população, tela cheia exclusiva, VSync off e taxa de atualização = máximo do monitor. |
| **Jogos instalados no PC** | Tabela com jogo, launcher, disco (SSD/HD), tamanho, pasta e executável; destaca jogos em HD; botões **Adicionar pasta de jogo** (pasta manual) e **Limpar pastas manuais**. Fontes: Steam (todas as bibliotecas), Epic Games, GOG, Rockstar, EA, Ubisoft Connect, Battle.net, Riot Games, Xbox (qualquer unidade `X:\XboxGames`), instaladores próprios e pastas manuais. |
| **Plano de energia** | Ativa "Alto desempenho". |
| **Modo Jogo** | Ativa o Modo Jogo do Windows. |
| **GameDVR** | Desativa a gravação em segundo plano. |
| **Tela cheia (FSO)** | Desativa as otimizações de tela cheia (global + executáveis de **todos os jogos detectados** e FiveM). |
| **Preferência de GPU** | GPU dedicada como preferida para o FiveM e para os executáveis de todos os jogos detectados. |
| **Prioridade de CPU + Power Throttling (avançado)** | `Win32PrioritySeparation=38` e `PowerThrottlingOff=1` — mais tempo de CPU ao jogo em primeiro plano. |
| **HAGS** | Agendamento de GPU por hardware — opcional, requer reiniciar. |

### 3. Inicialização
Lista tudo o que abre com o Windows (Run do usuário/sistema/32 bits + pastas Inicializar), com marcação
**"SUGERIDO DESATIVAR"** para bloat conhecido. Nada é desinstalado: usa o mecanismo `StartupApproved` (o mesmo
do Gerenciador de Tarefas) e dá para reativar quando quiser.

### 4. Limpeza (arquivos desnecessários)
| Categoria | Idade mín. | Padrão |
|---|---|---|
| Arquivos temporários do usuário (`%TEMP%`) | 2 dias | marcada |
| Arquivos temporários do Windows (`C:\Windows\Temp`) | 2 dias | marcada |
| Relatórios de erro e crash dumps (WER / CrashDumps) | 7 dias | marcada |
| Cache de downloads do Windows Update | 7 dias | marcada |
| Instaladores antigos de drivers (`C:\NVIDIA`, `C:\AMD`) | 7 dias | marcada |
| Caches do Discord | 7 dias | marcada |
| Cache de shaders do DirectX (`D3DSCache`) | 7 dias | **desmarcada** |
| Caches de navegadores (Chrome / Edge, todos os perfis) | 7 dias | **desmarcada** |
| Restos de downloads do Steam | 7 dias | **desmarcada** |
| Logs e crashes antigos do FiveM *(se instalado)* | 3 dias | marcada |

- Mostra quanto cada categoria ocupa antes de limpar; informa quanto foi liberado no final.
- Opção **"Enviar para a Lixeira em vez de excluir permanentemente"** (marcada por padrão) — usa `SHFileOperationW`.
- Nunca segue links/junctions, nunca apaga pasta raiz, ignora arquivos em uso e nunca desinstala nada.

### 5. Backups
Cada aplicação cria uma sessão em `%LOCALAPPDATA%\MouraoTech\backups\AAAA-MM-DD-HHMMSS\` com cópia dos arquivos
alterados, fotografia das chaves de registro, plano de energia anterior e `manifest.json`. **Restaurar** devolve
tudo ao estado anterior.

### 6. Guia BIOS / GPU
Gerado conforme o hardware: dual channel + XMP/DOCP com atalho de BIOS por fabricante, checklists NVIDIA/AMD,
taxa de atualização do monitor, preset do FiveM e teto de ~140 FPS do GTA V Legacy. Botões **Abrir painel da GPU**
(tenta abrir NVIDIA/AMD; se não achar, abre as configurações de vídeo do Windows) e **Copiar guia**.

---

## Segurança, logs e reversibilidade

- **Nada é feito sem backup** nas otimizações (arquivos + registro + plano de energia). A limpeza só toca lixo
  antigo de pastas conhecidas e, por padrão, manda para a Lixeira.
- Log em arquivo: `%LOCALAPPDATA%\MouraoTech\logs\app.log`.
- O programa **não mexe na BIOS** nem no **Painel NVIDIA/AMD** (entrega detecção + guia + atalho para abrir o painel);
  não usa API não documentada da NVIDIA para não arriscar corromper perfis de driver.
- O FiveM precisa estar **fechado** para aplicar o preset gráfico (o programa avisa).

## Assinatura digital do .exe

Assinar o executável faz o UAC mostrar o **nome do publicador** em vez de "Publicador desconhecido" e é o caminho
para o SmartScreen deixar de bloquear/avisar em outros PCs.

### Opções de certificado

| Opção | Custo aprox. | SmartScreen | Observações |
|---|---|---|---|
| **Autoassinado** (grátis) | R$ 0 | Só some nos PCs onde você instalar o certificado como confiável | Bom para testes e para os seus próprios PCs; não serve para distribuir |
| **Azure Trusted Signing** (Microsoft) | ~US$ 10/mês | Reputação construída com o tempo | Certificado gerenciado na nuvem, ideal para CI; exige validação de organização (verifique disponibilidade para sua região/CNPJ) |
| **OV (Organization Validation)** de CA (Sectigo, SSL.com, DigiCert, Certum...) | ~US$ 200–400/ano | Reputação construída com downloads/instalações | Desde 2023 a chave privada precisa ficar em token USB/HSM ou nuvem (eSigner, KeyLocker) |
| **EV (Extended Validation)** | ~US$ 300–600/ano | Reputação imediata | Validação mais rígida da empresa; mesmo requisito de token/HSM/nuvem |
| **SignPath Foundation / Certum OSS** | Grátis ou barato | Como OV | Apenas para projetos de código aberto |

### Passo a passo (certificado instalado no Windows, token/HSM ou PFX)

1. Instale o `signtool` (vem no Windows SDK):
   ```powershell
   winget install Microsoft.WindowsSDK.10.0.26100
   ```
2. Instale o certificado no repositório do usuário (`Cert:\CurrentUser\My`) — no caso de token/HSM, instale o driver
   do token e importe o certificado; a chave privada fica no hardware.
3. Assine com o script do projeto (já inclui timestamp RFC 3161 e verificação `/pa`):
   ```powershell
   .\tools\sign_exe.ps1 -Subject "Mourao Tech"                       # por nome do certificado (token/HSM/loja)
   .\tools\sign_exe.ps1 -Thumbprint "0123...ABCD"                    # por thumbprint SHA-1
   .\tools\sign_exe.ps1 -Pfx C:\cert\mourao.pfx -Password (Read-Host -AsSecureString)
   ```
4. Confira manualmente (opcional):
   ```powershell
   Get-AuthenticodeSignature "dist\Mourao Tech.exe" | Format-List Status, SignerCertificate, TimeStamperCertificate
   ```

### Certificado autoassinado (grátis, para os seus PCs)

```powershell
# 1) Criar o certificado de assinatura de código (PowerShell como administrador)
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=Mourao Tech (Teste)" `
  -KeyUsage DigitalSignature -CertStoreLocation "Cert:\CurrentUser\My" `
  -NotAfter (Get-Date).AddYears(3) -FriendlyName "Mourao Tech Code Signing (teste)"

# 2) Confiar no certificado neste PC (raiz + editores confiáveis) — só faça isso em PCs seus
Export-Certificate -Cert $cert -FilePath "$env:TEMP\mourao_tech_test.cer" | Out-Null
Import-Certificate -FilePath "$env:TEMP\mourao_tech_test.cer" -CertStoreLocation "Cert:\CurrentUser\Root" | Out-Null
Import-Certificate -FilePath "$env:TEMP\mourao_tech_test.cer" -CertStoreLocation "Cert:\CurrentUser\TrustedPublisher" | Out-Null

# 3) Assinar e verificar
.\tools\sign_exe.ps1 -Subject "Mourao Tech (Teste)"
```

Em outros PCs o autoassinado continua sendo "publicador desconhecido" até o certificado `.cer` ser importado como
confiável — por isso ele **não substitui** um certificado de CA para distribuição.

### Azure Trusted Signing (resumo)

Instale o cliente `Microsoft.Trusted.Signing.Client` (NuGet), crie a conta/recurso no Azure e assine com o
`signtool` usando o dlib + metadata.json gerados no portal:

```powershell
signtool sign /v /fd SHA256 /tr http://timestamp.acs.microsoft.com /td SHA256 `
  /dlib "C:\caminho\Azure.CodeSigning.Dlib.dll" /dmdf "C:\caminho\metadata.json" `
  "dist\Mourao Tech.exe"
```

### Boas práticas e pegadinhas
- Use sempre **SHA-256** (`/fd SHA256`) e **timestamp** (`/tr ... /td SHA256`) — o script já faz.
- **EV** dá reputação imediata no SmartScreen; **OV/Azure Trusted Signing** vão ganhando reputação com o tempo.
- Se o Defender/SmartScreen marcar o `.exe` como falso positivo mesmo assinado, envie o arquivo em
  <https://www.microsoft.com/en-us/wdsi/filesubmission> e aguarde a revisão.
- Nunca versione PFX/senha no git (o `.gitignore` já ignora `*.pfx`, `*.p12`, `*.snk`, `*.cer`).
- Reassine o `.exe` **depois** de cada `build_exe.cmd` (o build gera um binário novo, sem assinatura).

## Limitações conhecidas

- **BIOS e painel NVIDIA/AMD não são alterados automaticamente.** O app detecta, alerta e entrega o guia + botão para
  abrir o painel da GPU. Não usa API não documentada da NVIDIA (NVAPI DRS) para não arriscar corromper perfis de driver.
- **Detecção de jogos é heurística.** Cobre Steam (todas as bibliotecas), Epic, GOG, Rockstar, EA, Ubisoft Connect,
  Battle.net, Riot Games, Xbox (`X:\XboxGames` em qualquer unidade), instaladores próprios filtrados por publisher e
  pastas manuais. Launchers exóticos, manifests do EA App fora do registro ou instalações portáteis podem não
  aparecer — use **Adicionar pasta de jogo**.
- **Limpeza não tem backup:** só apaga arquivos antigos (2 a 7 dias) de pastas conhecidas de temporários, relatórios
  de erro e caches, ignora arquivos em uso e links/junctions e, por padrão, envia para a Lixeira. Revise as categorias
  desmarcadas (caches de navegador, shaders, Steam) antes de marcá-las.
- **Pontuação (0–100) é heurística**, baseada em regras (RAM, disco, monitor, Windows, inicialização, FiveM) — não é
  benchmark e não mede FPS.
- **Sem assinatura digital:** o `.exe` é um binário PyInstaller sem certificado; em outros PCs o SmartScreen/antivírus
  pode exibir "Windows protegeu seu PC". Para distribuição pública, assine o executável (e rode o
  `CHECKLIST_VALIDACAO.md` antes).
- **Validado a fundo em um PC** (Windows 10 19045, Ryzen 5 5600G, RTX 3060, pt-BR). Outras combinações (Windows 11,
  GPU AMD, 1 pente de RAM, Windows em outro idioma, PC sem Python) devem passar pelo `CHECKLIST_VALIDACAO.md`.
- **Só pt-BR e Windows 10/11.** O modo CLI (`--diag`/`--json`/`--html`) é somente leitura e roda sem elevar; a GUI
  sempre pede administrador.
- **`--uac-admin`** faz o `.exe` pedir UAC até para `--version`/`--diag`; para diagnóstico em terminal prefira
  `python -m mourao_tech --diag`.
- **HAGS e ajustes de CPU** exigem reiniciar (HAGS) e podem piorar o frame time em casos isolados — reverta pelo
  backup em Backups se notar engasgos.
- **Refatoração pendente (não funcional):** a UI está concentrada em `app.py` (~1.350 linhas); dividir por página
  é o próximo passo de manutenção.
- **Sem auto-update, tray ou instalador compilado:** o `.iss` do Inno Setup está pronto, mas o instalador precisa ser
  compilado à parte no Inno Setup 6.

## Estrutura do projeto

```
mourao-tech/
├─ Iniciar Mourão Tech.cmd     atalho que eleva via UAC e abre sem console
├─ run_mourao_tech.py          ponto de entrada (usado pelo PyInstaller)
├─ build_exe.cmd               gera dist/Mourão Tech.exe (--uac-admin, versão, ícone)
├─ installer/mourao_tech.iss   script do Inno Setup 6 (instalador opcional)
├─ tools/make_icon.py          gerador do ícone (sem dependências)
├─ tools/version_info.txt      recursos de versão do .exe
├─ .github/workflows/tests.yml CI (windows-latest, Python 3.12/3.13)
├─ assets/mourao_tech.ico      ícone
├─ mourao_tech/
│  ├─ __main__.py / cli.py     entrada e CLI (--diag, --json, --html)
│  ├─ app.py                   interface gráfica (Tkinter), auto-elevação, instância única, atalhos
│  ├─ theme.py / widgets.py    tema escuro e componentes
│  ├─ diagnostics.py           coleta (PowerShell/CIM, winreg, ctypes, nvidia-smi, tasklist, ping)
│  ├─ diag_script.py           script PowerShell embutido (hardware -> JSON)
│  ├─ display.py               modos de vídeo via EnumDisplaySettingsW
│  ├─ analysis.py              alertas, pontuação e recomendações
│  ├─ fivem_preset.py          preset do gta5_settings.xml (perfis e avaliação)
│  ├─ games.py                 leitura de todos os jogos instalados + pastas manuais
│  ├─ cleanup.py               limpeza segura (inclui envio para a Lixeira)
│  ├─ startup.py               programas de inicialização (StartupApproved)
│  ├─ optimizer.py             aplicação das otimizações com backup
│  ├─ backup.py                sessões de backup e restauração
│  ├─ registry_utils.py        leitura/escrita/snapshot do Registro
│  ├─ guides.py                texto do guia + abrir painel da GPU
│  ├─ report.py                relatórios texto/HTML e histórico de pontuação
│  └─ applog.py                log em arquivo
└─ tests/                      65 testes (inclui GUI smoke opcional com MOURAO_GUI_TEST=1)
```

## Testes

```bat
python -m unittest discover -s tests -t . -v
set MOURAO_GUI_TEST=1 && python -m unittest tests.test_gui_smoke -v
```
