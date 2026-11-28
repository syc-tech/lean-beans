import SproutTask
import BeansRuntime

@[extern "beans_box_run"] private opaque boxRun (mode : UInt32) : UInt32

def main (args : List String) : IO UInt32 := do
  match args with
  | ["--internal-box", mode] =>
    let some n := mode.toNat? | return 1
    return boxRun n.toUInt32
  | _ => runBeans args
