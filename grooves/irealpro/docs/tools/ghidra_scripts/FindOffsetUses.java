import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;

public class FindOffsetUses extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        long want = Long.decode(args[0]);
        StringBuilder sb = new StringBuilder();
        Listing listing = currentProgram.getListing();
        InstructionIterator it = listing.getInstructions(true);
        while (it.hasNext()) {
            Instruction insn = it.next();
            boolean hit = false;
            for (int opi = 0; opi < insn.getNumOperands(); opi++) {
                for (Object o : insn.getOpObjects(opi)) {
                    if (o instanceof Scalar && ((Scalar)o).getUnsignedValue() == want) hit = true;
                }
            }
            if (hit) {
                Function f = getFunctionContaining(insn.getAddress());
                sb.append(insn.getAddress()).append(' ')
                  .append(insn.toString()).append(' ')
                  .append(f == null ? "?" : f.getName() + "@" + f.getEntryPoint())
                  .append('\n');
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/offset_uses.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote offset_uses.txt: " + sb.length() + " chars");
    }
}
