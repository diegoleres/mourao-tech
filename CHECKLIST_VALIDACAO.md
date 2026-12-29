# Checklist de validação — Mourão Tech v1.3.0 (Criado por Diego Mourão)

Use este roteiro para validar o app em **outro PC** antes de distribuir em escala.
Anote o resultado de cada item (OK / falhou + print) e, se algo falhar, envie junto:
`%LOCALAPPDATA%\MouraoTech\logs\app.log` e o relatório gerado em **Painel → Exportar HTML**.

## 0. Antes de começar
- [ ] Baixar o zip da release (ou a pasta `mourao-tech` + `dist\Mourao Tech.exe`).
- [ ] Confirmar a versão: `python -m mourao_tech --version` → deve mostrar `1.3.0 — Criado por Diego Mourão` (ou Propriedades → Detalhes do `.exe`).
- [ ] Anotar a máquina: Windows (10/11, build), CPU, GPU (NVIDIA/AMD/integrada), RAM (pentes e MHz), monitores, idioma do Windows.

## 1. Abertura e administrador
- [ ] Duplo clique em `dist\Mourao Tech.exe` → o Windows pede UAC; aceitar → janela abre com selo **ADMINISTRADOR**.
- [ ] Fechar e abrir de novo pelo `.exe` com outro aberto → deve aparecer "O Mourão Tech já está aberto" (instância única).
- [ ] Se houver Python: `Iniciar Mourão Tech.cmd` → também pede UAC e abre; `python -m mourao_tech` sem admin → reabre elevado (ou avisa se o UAC for recusado).
- [ ] Clicar em **Reanalisar** (ou F5) → termina em ~3–6 s sem travar a janela.

## 2. Painel
- [ ] Pontuação e categorias fazem sentido com o PC testado (ex.: 1 pente de RAM → alerta **CRÍTICO** de canal único).
- [ ] Cartões: CPU, GPU (com VRAM; em NVIDIA, dados "agora"), RAM (MHz + canal + slots), monitor (Hz atual/máx.), placa-mãe, jogos.
- [ ] Alertas esperados conforme o caso: canal único, XMP/DOCP, disco quase cheio, jogos no HD, Windows 10 EOL, overlays, rede.
- [ ] **Exportar HTML** e **Exportar TXT** → arquivo abre e contém todas as seções.
- [ ] **Copiar diagnóstico** → cola no Bloco de Notas com o texto completo.
- [ ] Fechar e abrir o app: a linha "Última análise: X → ±Y pontos" aparece.

## 3. Otimizações (usar um PC de teste ou aceitar o backup)
- [ ] Marcar tudo e clicar **Aplicar otimizações selecionadas** → confirma → log mostra "OK ..." e informa a pasta do backup.
- [ ] Clicar **Aplicar** de novo → "Tudo o que foi selecionado já está aplicado".
- [ ] Verificar no PC: plano de energia, Modo Jogo, GameDVR, FSO (Layers do `.exe` dos jogos), preferência de GPU, `Win32PrioritySeparation=38` + `PowerThrottlingOff=1`, HAGS (se marcado).
- [ ] **Backups → Restaurar selecionado** → confirma → valores/arquivos voltam ao estado anterior (reexecutar diagnóstico e comparar).
- [ ] Em PC com FiveM: com o jogo fechado, aplicar preset **Equilibrado** e depois **Máximo FPS**; abrir o FiveM e conferir em Configurações → Gráficos; com o FiveM aberto, o app deve recusar/avisar.
- [ ] Jogos: conferir a tabela (nome, launcher, SSD/HD, tamanho, pasta). Testar **Adicionar pasta de jogo** e **Limpar pastas manuais**.
- [ ] Em PC sem FiveM: a seção FiveM não aparece e o resto funciona igual.

## 4. Inicialização
- [ ] Lista mostra itens do usuário e do sistema (itens do sistema exigem admin — com UAC aceito devem estar habilitados).
- [ ] Desmarcar 1 item do usuário → Aplicar → conferir no Gerenciador de Tarefas → Inicializar (deve ficar desativado).
- [ ] Reativar e/ou restaurar pelo backup → item volta a ficar ativo.

## 5. Limpeza
- [ ] Categorias aparecem com tamanho/quantidade; as opcionais (D3DSCache, navegadores, Steam) começam **desmarcadas**.
- [ ] Com **"Enviar para a Lixeira"** marcado: limpar uma categoria pequena (ex.: Logs do FiveM ou WER) → arquivos aparecem na Lixeira e contador atualiza.
- [ ] Desmarcar a Lixeira e repetir em categoria pequena → arquivos somem sem ir para a Lixeira.
- [ ] Nada em uso é apagado; erros aparecem como "ignorado(s)/em uso" no log.

## 6. Guia BIOS/GPU
- [ ] Texto cita a placa-mãe/CPU/GPU corretas e o passo a passo de dual channel/XMP de acordo com o fabricante.
- [ ] **Abrir painel da GPU** abre o painel NVIDIA/AMD (ou as configurações de vídeo do Windows, se não encontrar).
- [ ] **Copiar guia** funciona.

## 7. CLI e relatórios (com Python)
- [ ] `python -m mourao_tech --diag` → relatório completo no terminal.
- [ ] `python -m mourao_tech --json` → JSON válido (testar em https://jsonlint.com se precisar).
- [ ] `python -m mourao_tech --html rel.html` → HTML gerado e abre no navegador.

## 8. Combinações recomendadas de máquina
| Máquina | O que valida |
|---|---|
| Windows 11 (build 22631/26100+) | coleta CIM, `Get-PhysicalDisk`, UI, HAGS |
| GPU AMD ou Intel | ausência do nvidia-smi não quebra o Painel; guia AMD correto |
| 1 pente de RAM / 4 pentes | detecção de canal único e dual |
| Sem FiveM | app genérico sem erros |
| Windows em en-US/es | parsing de `ping`, `powercfg` e `tasklist` |
| Sem Python instalado | `.exe` onefile funciona sozinho |

## 9. Critério de aprovação
- Nenhum erro no log (`%LOCALAPPDATA%\MouraoTech\logs\app.log`) durante o roteiro.
- Backups restauram fielmente; limpeza respeita Lixeira e arquivos em uso.
- Nenhum antivírus/SmartScreen bloqueando (se bloquear: reportar como limitação de assinatura, não bug).
