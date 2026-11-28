import Lake

open System Lake DSL

package «lean-beans» where
  version := v!"0.1.0"
  moreLinkArgs := if System.Platform.isWindows then #["-ladvapi32"] else #[]

target beansCrypto pkg : FilePath := do
  let src ← inputTextFile (pkg.dir / "crypto" / "box.c")
  let vendor ← inputTextFile (pkg.dir / "crypto" / "vendor" / "hydrogen.c")
  let inputs ← (Job.collectArray #[src, vendor]).mapM fun files => pure files[0]!
  let cc ← if System.Platform.isWindows then getLeanCc else pure ("cc" : FilePath)
  buildO (pkg.buildDir / "crypto" / "box.o") inputs #[] #["-O2"] cc

lean_lib BeansRuntime where
  moreLinkObjs := #[`@/beansCrypto]
  needs :=
  #[`@/channelSource, `@/eventSource, `@/cryptoLicense, `@/sproutGitSource, `@/historySource, `@/replicationSource, `@/serverSource, `@/proofSource, `@/groupsSource, `@/workspaceSource, `@/workspaceHtml, `@/workspaceJs,
    `@/workspaceCss, `@/mathRenderer, `@/markdownRenderer, `@/mathLicense, `@/markdownLicense, `@/clientSource,
    `@/terminalSource, `@/runtimeToolchain, `@/desktopLock, `@/desktopCrate, `@/desktopConfig, `@/desktopBuild,
    `@/desktopMain, `@/desktopIcon]

lean_lib SproutTask

@[default_target] lean_exe beans where
  root := `Main
  needs :=
  #[`@/channelSource, `@/eventSource, `@/cryptoLicense, `@/sproutGitSource, `@/historySource, `@/replicationSource, `@/serverSource, `@/proofSource, `@/groupsSource, `@/workspaceSource, `@/workspaceHtml, `@/workspaceJs,
    `@/workspaceCss, `@/mathRenderer, `@/markdownRenderer, `@/mathLicense, `@/markdownLicense, `@/clientSource,
    `@/terminalSource, `@/runtimeToolchain, `@/desktopLock, `@/desktopCrate, `@/desktopConfig, `@/desktopBuild,
    `@/desktopMain, `@/desktopIcon]

@[default_target] lean_exe «git-remote-beans» where
  root := `GitRemoteBeans
  needs :=
  #[`@/channelSource, `@/eventSource, `@/cryptoLicense, `@/sproutGitSource, `@/historySource, `@/replicationSource, `@/serverSource, `@/proofSource, `@/groupsSource, `@/workspaceSource, `@/workspaceHtml, `@/workspaceJs,
    `@/workspaceCss, `@/mathRenderer, `@/markdownRenderer, `@/mathLicense, `@/markdownLicense, `@/clientSource,
    `@/terminalSource, `@/runtimeToolchain, `@/desktopLock, `@/desktopCrate, `@/desktopConfig, `@/desktopBuild,
    `@/desktopMain, `@/desktopIcon]

input_file channelSource where path := "ui/event-channel.js"

input_file eventSource where path := "bean_events.py"

input_file proofSource where path := "bounties.py"

input_file serverSource where path := "beans.py"

input_file groupsSource where path := "groups.py"

input_file workspaceSource where path := "node_ui.py"

input_file workspaceHtml where path := "ui/index.html"

input_file workspaceJs where path := "ui/app.js"

input_file workspaceCss where path := "ui/style.css"

input_file mathRenderer where path := "ui/vendor/katex.min.js"

input_file markdownRenderer where path := "ui/vendor/markdown-it.min.js"

input_file mathLicense where path := "ui/vendor/KATEX-LICENSE"

input_file markdownLicense where path := "ui/vendor/MARKDOWN-IT-LICENSE"

input_file clientSource where path := "clients.py"

input_file terminalSource where path := "tui.py"

input_file runtimeToolchain where path := "lean-toolchain"

input_file desktopLock where path := "desktop/Cargo.lock"

input_file desktopCrate where path := "desktop/Cargo.toml"

input_file desktopConfig where path := "desktop/tauri.conf.json"

input_file desktopBuild where path := "desktop/build.rs"

input_file desktopMain where path := "desktop/src/main.rs"

input_file desktopIcon where path := "desktop/icon.hex"

input_file replicationSource where path := "replication.py"

input_file historySource where path := "history.py"

input_file sproutGitSource where path := "sprout_git.py"

@[default_target] lean_exe «git-remote-bean» where
  root := `GitRemoteBean

input_file cryptoLicense where path := "crypto/vendor/LICENSE"
