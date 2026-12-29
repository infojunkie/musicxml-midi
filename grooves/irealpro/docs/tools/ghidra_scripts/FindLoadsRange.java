import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;

public class FindLoadsRange extends GhidraScript {
    public void run() throws Exception {
        long lo = Long.decode(getScriptArgs()[0]);
        long hi = Long.decode(getScriptArgs()[1]);
        StringBuilder sb = new StringBuilder();
        InstructionIterator it = currentProgram.getListing().getInstructions(true);
        while (it.hasNext()) {
            Instruction insn = it.next();
            String m = insn.getMnemonicString().toUpperCase();
            if (!m.startsWith("MOV")) continue;
            // source operand (op >= 1) must be memory with displacement in range
            for (int opi = 1; opi < insn.getNumOperands(); opi++) {
                long disp = -1; boolean mem = false, reg = false;
                for (Object o : insn.getOpObjects(opi)) {
                    if (o instanceof Scalar) disp = ((Scalar)o).getUnsignedValue();
                    if (o instanceof ghidra.program.model.address.Address) mem = true;
                }
                if (disp >= lo && disp <= hi) {
                    Function f = getFunctionContaining(insn.getAddress());
                    sb.append(insn.getAddress()).append(' ')
                      .append(insn.toString()).append(' ')
                      .append(f == null ? "?" : f.getName() + "@" + f.getEntryPoint())
                      .append('\n');
                }
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/loads_range.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote loads_range.txt chars=" + sb.length());
    }
}
